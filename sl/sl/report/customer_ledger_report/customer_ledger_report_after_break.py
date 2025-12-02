# # # Copyright (c) 2023, hammad and contributors
# # # For license information, please see license.txt
# # # Copyright (c) 2023, hammad and contributors
# # # For license information, please see license.txt
# # # # Copyright (c) 2023, hammad and contributors
# # # # For license information, please see license.txt
from collections import OrderedDict
from console import console
import frappe
from frappe import _, _dict
from frappe.utils import cstr, getdate
from six import iteritems
from erpnext import get_company_currency, get_default_company
from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import (
	get_accounting_dimensions,
	get_dimension_with_children,
)
from erpnext.accounts.report.financial_statements import get_cost_centers_with_children
from erpnext.accounts.report.utils import convert_to_presentation_currency, get_currency
from erpnext.accounts.utils import get_account_currency
TRANSLATIONS = frappe._dict()
def execute(filters=None):
	if not filters:
		return [], []
	account_details = {}
	if filters and filters.get("print_in_account_currency") and not filters.get("account"):
		frappe.throw(_("Select an account to print in account currency"))
	for acc in frappe.db.sql("""select name, is_group from tabAccount""", as_dict=1):
		account_details.setdefault(acc.name, acc)
	if filters.get("party"):
		filters.party = frappe.parse_json(filters.get("party"))
	validate_filters(filters, account_details)
	validate_party(filters)
	filters = set_account_currency(filters)
	columns = get_columns(filters)
	update_translations()
	res = get_result(filters, account_details)
	return columns, res

def update_translations():
	TRANSLATIONS.update(
		dict(OPENING=_("Opening"), TOTAL=_("Total"), CLOSING_TOTAL=_("Closing (Opening + Total)"))
	)

def validate_filters(filters, account_details):
	if not filters.get("company"):
		frappe.throw(_("{0} is mandatory").format(_("Company")))
	if not filters.get("from_date") and not filters.get("to_date"):
		frappe.throw(
			_("{0} and {1} are mandatory").format(frappe.bold(_("From Date")), frappe.bold(_("To Date")))
		)
	if filters.get("account"):
		filters.account = frappe.parse_json(filters.get("account"))
		for account in filters.account:
			if not account_details.get(account):
				frappe.throw(_("Account {0} does not exists").format(account))
	if filters.get("account") and filters.get("group_by") == "Group by Account":
		filters.account = frappe.parse_json(filters.get("account"))
		for account in filters.account:
			if account_details[account].is_group == 0:
				frappe.throw(_("Can not filter based on Child Account, if grouped by Account"))
	if filters.get("voucher_no") and filters.get("group_by") in ["Group by Voucher"]:
		frappe.throw(_("Can not filter based on Voucher No, if grouped by Voucher"))
	if filters.from_date > filters.to_date:
		frappe.throw(_("From Date must be before To Date"))
	if filters.get("project"):
		filters.project = frappe.parse_json(filters.get("project"))
	if filters.get("cost_center"):
		filters.cost_center = frappe.parse_json(filters.get("cost_center"))

def validate_party(filters):
	party_type, party = filters.get("party_type"), filters.get("party")
	if party and party_type:
		for d in party:
			if not frappe.db.exists(party_type, d):
				frappe.throw(_("Invalid {0}: {1}").format(party_type, d))

def set_account_currency(filters):
	if filters.get("account") or (filters.get("party") and len(filters.party) == 1):
		filters["company_currency"] = frappe.get_cached_value(
			"Company", filters.company, "default_currency"
		)
		account_currency = None
		if filters.get("account"):
			if len(filters.get("account")) == 1:
				account_currency = get_account_currency(filters.account[0])
			else:
				currency = get_account_currency(filters.account[0])
				is_same_account_currency = True
				for account in filters.get("account"):
					if get_account_currency(account) != currency:
						is_same_account_currency = False
						break

				if is_same_account_currency:
					account_currency = currency
		elif filters.get("party"):
			gle_currency = frappe.db.get_value(
				"GL Entry",
				{"party_type": filters.party_type, "party": filters.party[0], "company": filters.company},
				"account_currency",
			)
			if gle_currency:
				account_currency = gle_currency
			else:
				account_currency = (
					None
					if filters.party_type in ["Employee", "Student", "Shareholder", "Member"]
					else frappe.db.get_value(filters.party_type, filters.party[0], "default_currency")
				)
		filters["account_currency"] = account_currency or filters.company_currency
		if filters.account_currency != filters.company_currency and not filters.presentation_currency:
			filters.presentation_currency = filters.account_currency
	return filters


def get_result(filters, account_details):
    """
    Fetch and process detailed GL entries to produce the final result.
    """
    if not isinstance(filters, dict):
        frappe.log_error(f"Expected filters to be a dict, got: {type(filters)}", "Invalid Filters Type")
        raise TypeError("Filters should be a dictionary")

    # Step 1: Determine accounting dimensions
    accounting_dimensions = []
    if filters.get("include_dimensions"):
        accounting_dimensions = get_accounting_dimensions()

    # Step 2: Fetch GL entries
    # gl_entries = get_gl_entries(filters, accounting_dimensions)

    # Step 3: Enhance GL entries with detailed information
    detailed_gl_entries = create_detailed_gl_entries(accounting_dimensions, filters)

    # Step 4: Process the enhanced GL entries
    data = get_data_with_opening_closing(
        filters, account_details, accounting_dimensions, detailed_gl_entries
    )

    # Step 5: Get the final result
    # result = get_result_as_list(data, filters)
    # return result


# def get_result(filters, account_details):
#     accounting_dimensions = []
#     if filters.get("include_dimensions"):
#         accounting_dimensions = get_accounting_dimensions()
    
#     # Fetch detailed GL entries
#     gl_entries = get_gl_entries(filters, accounting_dimensions)
#     # console(gl_entries).log()  # Debug the fetched GL entries

#     # Process the GL entries
#     data = get_data_with_opening_closing(filters, account_details, accounting_dimensions, gl_entries)
#     console(data).log()  # Debug the processed data

#     # Get the final result
    result = get_result_as_list(data, filters)
    console(result).log()  # Debug the final result

    return result


def get_gl_entries(filters, accounting_dimensions):
    # Get the currency map for presentation currency conversion
    currency_map = get_currency(filters)

    # Fields to be included based on filters
    select_fields = "debit, credit, debit_in_account_currency, credit_in_account_currency"

    order_by_statement = "order by posting_date, account, creation"
    if filters.get("include_dimensions"):
        order_by_statement = "order by posting_date, creation"
    elif filters.get("group_by") == "Group by Voucher":
        order_by_statement = "order by posting_date, voucher_type, voucher_no"
    elif filters.get("group_by") == "Group by Account":
        order_by_statement = "order by account, posting_date, creation"

    # Accounting dimensions (if any)
    dimension_fields = ""
    if accounting_dimensions:
        dimension_fields = ", ".join(accounting_dimensions) + ","

    # Main SQL query
    gl_entries_query = f"""
        SELECT
            gl.name AS gl_entry,
            gl.posting_date AS posting_date,
            gl.account,
            gl.party_type,
            gl.party,
            gl.voucher_type,
            gl.voucher_no,
            {dimension_fields}
            gl.cost_center,
            gl.project,
            gl.against_voucher_type,
            gl.against_voucher,
            gl.account_currency,
            gl.remarks,
            gl.against,
            gl.is_opening,
            gl.creation,
            {select_fields}
        FROM
            `tabGL Entry` gl
        WHERE
            gl.company = %(company)s
            AND (
                (gl.voucher_type = 'Journal Entry' AND gl.account = 'Debtors - SL')
                OR (gl.voucher_type = 'Sales Invoice' AND gl.against = 'Sales - SL')
            )
            {new_conditions(filters)}
        {order_by_statement}
    """

    # Fetch GL entries
    gl_entries = frappe.db.sql(gl_entries_query, filters, as_dict=1)
    frappe.log_error(f"GL Entries Query: {gl_entries_query}", "Debug Log")

    return gl_entries


def create_detailed_gl_entries(gl_entries, filters):
    # Process Sales Invoice details
    detailed_gl_entries = []
    for entry in gl_entries:
        if entry.get("voucher_type") == "Sales Invoice":
            # Fetch all rows from the Sales Invoice Item table
            sales_invoice_items = frappe.get_all(
                "Sales Invoice Item",
                fields=["item_name", "qty", "rate", "amount", "item_code", "item_type"],
                filters={"parent": entry["voucher_no"]},
            )

            # Append each item as a separate GL entry
            for item in sales_invoice_items:
                new_entry = entry.copy()
                new_entry.update({
                    "item_name": item["item_name"],
                    "item_qty": item["qty"],
                    "item_rate": item["rate"],
                    "item_amount": item["amount"],
                    "item_code": item["item_code"],
                    "item_type": item["item_type"],
                })
                detailed_gl_entries.append(new_entry)
        else:
            # Append non-Sales Invoice GL entry as is
            detailed_gl_entries.append(entry)

    # Convert to presentation currency if required
    if filters.get("presentation_currency"):
        currency_map = get_currency(filters)
        detailed_gl_entries = convert_to_presentation_currency(
            detailed_gl_entries, currency_map, filters.get("company")
        )

    frappe.log_error(f"Processed Detailed GL Entries: {detailed_gl_entries}", "Debug Log")
    return detailed_gl_entries


# def get_gl_entries(filters, accounting_dimensions):
#     # Get the currency map for presentation currency conversion
#     currency_map = get_currency(filters)
#     # console(currency_map).log()

#     # Fields to be included based on filters
#     select_fields = "debit, credit, debit_in_account_currency, credit_in_account_currency"
#     # console(select_fields).log()

#     order_by_statement = "order by posting_date, account, creation"
#     # console(order_by_statement).log()

#     # Custom ordering based on user preferences
#     if filters.get("include_dimensions"):
#         order_by_statement = "order by posting_date, creation"
#         # console(order_by_statement).log()
#     elif filters.get("group_by") == "Group by Voucher":
#         order_by_statement = "order by posting_date, voucher_type, voucher_no"
#         # console(order_by_statement).log()
#     elif filters.get("group_by") == "Group by Account":
#         order_by_statement = "order by account, posting_date, creation"
#         # console(order_by_statement).log()

#     # Accounting dimensions (if any)
#     dimension_fields = ""
#     if accounting_dimensions:
#         dimension_fields = ", ".join(accounting_dimensions) + ","
#         # console(dimension_fields).log()

#     # Main SQL query
#     gl_entries_query = f"""
#         SELECT
#             gl.name AS gl_entry,
#             gl.posting_date AS posting_date,
#             gl.account,
#             gl.party_type,
#             gl.party,
#             gl.voucher_type,
#             gl.voucher_no,
#             {dimension_fields}
#             gl.cost_center,
#             gl.project,
#             gl.against_voucher_type,
#             gl.against_voucher,
#             gl.account_currency,
#             gl.remarks,
#             gl.against,
#             gl.is_opening,
#             gl.creation,
#             {select_fields}
#         FROM
#             `tabGL Entry` gl
#         WHERE
#             gl.company = %(company)s
#             AND (
#                 (gl.voucher_type = 'Journal Entry' AND gl.account = 'Debtors - SL')
#                 OR (gl.voucher_type = 'Sales Invoice' AND gl.against = 'Sales - SL')
#             )
#             {new_conditions(filters)}
#         {order_by_statement}
#     """
#     # console(gl_entries_query).log()

#     gl_entries = frappe.db.sql(gl_entries_query, filters, as_dict=1)
#     # console(gl_entries).log()

#     frappe.log_error(f"GL Entries Query: {gl_entries_query}", "Debug Log")

#     # Process Sales Invoice details
#     detailed_gl_entries = []
#     for entry in gl_entries:
#         console(entry).log()
#         if entry.get("voucher_type") == "Sales Invoice":
#             # Fetch all rows from the Sales Invoice Item table
#             sales_invoice_items = frappe.get_all(
#                 "Sales Invoice Item",
#                 fields=["item_name", "qty", "rate", "amount", "item_code", "item_type"],
#                 filters={"parent": entry["voucher_no"]},
#             )
#             console(sales_invoice_items).log()

#             # Append each item as a separate GL entry
#             for item in sales_invoice_items:
#                 new_entry = entry.copy()
#                 new_entry.update({
#                     "item_name": item["item_name"],
#                     "item_qty": item["qty"],
#                     "item_rate": item["rate"],
#                     "item_amount": item["amount"],
#                     "item_code": item["item_code"],
#                     "item_type": item["item_type"],
#                 })
#                 detailed_gl_entries.append(new_entry)
#                 console(new_entry).log()
#         else:
#             # Append non-Sales Invoice GL entry as is
#             detailed_gl_entries.append(entry)
#             console(entry).log()

#     # Convert to presentation currency if required
#     if filters.get("presentation_currency"):
#         detailed_gl_entries = convert_to_presentation_currency(
#             detailed_gl_entries, currency_map, filters.get("company")
#         )
#         console(detailed_gl_entries).log()

#     frappe.log_error(f"Processed GL Entries: {detailed_gl_entries}", "Debug Log")
#     return detailed_gl_entries






def get_conditions(filters):
	conditions = []
	if filters.get("account"):
		filters.account = get_accounts_with_children(filters.account)
		conditions.append("account in %(account)s")
	if filters.get("cost_center"):
		filters.cost_center = get_cost_centers_with_children(filters.cost_center)
		conditions.append("cost_center in %(cost_center)s")
	if filters.get("voucher_no"):
		conditions.append("voucher_no=%(voucher_no)s")
	if filters.get("group_by") == "Group by Party" and not filters.get("party_type"):
		conditions.append("party_type in ('Customer', 'Supplier')")
	if filters.get("party_type"):
		conditions.append("party_type=%(party_type)s")
	if filters.get("party"):
		conditions.append("party in %(party)s")
	if not (
		filters.get("account")
		or filters.get("party")
		or filters.get("group_by") in ["Group by Account", "Group by Party"]
	):
		conditions.append("posting_date >=%(from_date)s")
	conditions.append("(posting_date <=%(to_date)s or is_opening = 'Yes')")
	if filters.get("project"):
		conditions.append("project in %(project)s")
	if filters.get("finance_book"):
		if filters.get("include_default_book_entries"):
			conditions.append(
				"(finance_book in (%(finance_book)s, %(company_fb)s, '') OR finance_book IS NULL)"
			)
		else:
			conditions.append("finance_book in (%(finance_book)s)")
	if not filters.get("show_cancelled_entries"):
		conditions.append("is_cancelled = 0")
	from frappe.desk.reportview import build_match_conditions
	match_conditions = build_match_conditions("GL Entry")
	if match_conditions:
		conditions.append(match_conditions)
	if filters.get("include_dimensions"):
		accounting_dimensions = get_accounting_dimensions(as_list=False)
		if accounting_dimensions:
			for dimension in accounting_dimensions:
				if not dimension.disabled:
					if filters.get(dimension.fieldname):
						if frappe.get_cached_value("DocType", dimension.document_type, "is_tree"):
							filters[dimension.fieldname] = get_dimension_with_children(
								dimension.document_type, filters.get(dimension.fieldname)
							)
							conditions.append("{0} in %({0})s".format(dimension.fieldname))
						else:
							conditions.append("{0} in (%({0})s)".format(dimension.fieldname))

	return "and {}".format(" and ".join(conditions)) if conditions else ""

def new_conditions(filters):
    conditions = []
    if filters.get("account"):
        filters.account = get_accounts_with_children(filters.account)
        conditions.append("gl.account in %(account)s")
    if filters.get("cost_center"):
        conditions.append("gl.cost_center in %(cost_center)s")
    if filters.get("voucher_no"):
        conditions.append("gl.voucher_no=%(voucher_no)s")
    if filters.get("group_by") == "Group by Party" and not filters.get("party_type"):
        conditions.append("gl.party_type in ('Customer', 'Supplier')")
    if filters.get("party_type"):
        conditions.append("gl.party_type=%(party_type)s")
    if filters.get("party"):
        conditions.append("gl.party in %(party)s")
    if not (
        filters.get("account")
        or filters.get("party")
        or filters.get("group_by") in ["Group by Account", "Group by Party"]
    ):
        conditions.append("gl.posting_date >=%(from_date)s")
    conditions.append("(gl.posting_date <=%(to_date)s or gl.is_opening = 'Yes')")
    if filters.get("project"):
        conditions.append("gl.project in %(project)s")
    if filters.get("finance_book"):
        if filters.get("include_default_book_entries"):
            conditions.append(
                "(gl.finance_book in (%(finance_book)s, %(company_fb)s, '') OR finance_book IS NULL)"
            )
        else:
            conditions.append("gl.finance_book in (%(finance_book)s)")

    if not filters.get("show_cancelled_entries"):
        conditions.append("gl.is_cancelled = 0")
    from frappe.desk.reportview import build_match_conditions
    match_conditions = build_match_conditions("GL Entry")
    if match_conditions:
        conditions.append(match_conditions)
    if filters.get("include_dimensions"):
        accounting_dimensions = get_accounting_dimensions(as_list=False)
        if accounting_dimensions:
            for dimension in accounting_dimensions:
                if not dimension.disabled:
                    if filters.get(dimension.fieldname):
                        if frappe.get_cached_value("DocType", dimension.document_type, "is_tree"):
                            filters[dimension.fieldname] = get_dimension_with_children(
                                dimension.document_type, filters.get(dimension.fieldname)
                            )
                            conditions.append("{0} in %({0})s".format(dimension.fieldname))
                        else:
                            conditions.append("{0} in (%({0})s)".format(dimension.fieldname))
    return "and {}".format(" and ".join(conditions)) if conditions else ""

def get_accounts_with_children(accounts):
	if not isinstance(accounts, list):
		accounts = [d.strip() for d in accounts.strip().split(",") if d]
	all_accounts = []
	for d in accounts:
		if frappe.db.exists("Account", d):
			lft, rgt = frappe.db.get_value("Account", d, ["lft", "rgt"])
			children = frappe.get_all("Account", filters={"lft": [">=", lft], "rgt": ["<=", rgt]})
			all_accounts += [c.name for c in children]
		else:
			frappe.throw(_("Account: {0} does not exist").format(d))
	return list(set(all_accounts))

def get_data_with_opening_closing(filters, account_details, accounting_dimensions, gl_entries):
	data = []
	gle_map = initialize_gle_map(gl_entries, filters)
	totals, entries = get_accountwise_gle(filters, accounting_dimensions, gl_entries, gle_map)
	data.append(totals.opening)
	if filters.get("group_by") != "Group by Voucher (Consolidated)":
		for acc, acc_dict in iteritems(gle_map):
			# acc
			if acc_dict.entries:
				# opening
				data.append({})
				if filters.get("group_by") != "Group by Voucher":
					data.append(acc_dict.totals.opening)
				data += acc_dict.entries
				# totals
				data.append(acc_dict.totals.total)
				# closing
				if filters.get("group_by") != "Group by Voucher":
					data.append(acc_dict.totals.closing)
		data.append({})
	else:
		data += entries
	# totals
	data.append(totals.total)
	# closing
	data.append(totals.closing)
	return data

def get_totals_dict():
	def _get_debit_credit_dict(label):
		return _dict(
			account="'{0}'".format(label),
			debit=0.0,
			credit=0.0,
			debit_in_account_currency=0.0,
			credit_in_account_currency=0.0,
		)
	return _dict(
		opening=_get_debit_credit_dict(TRANSLATIONS.OPENING),
		total=_get_debit_credit_dict(TRANSLATIONS.TOTAL),
		closing=_get_debit_credit_dict(TRANSLATIONS.CLOSING_TOTAL),
	)
def group_by_field(group_by):
	if group_by == "Group by Party":
		return "party"
	elif group_by in ["Group by Voucher (Consolidated)", "Group by Account"]:
		return "account"
	else:
		return "voucher_no"

def initialize_gle_map(gl_entries, filters):
    gle_map = OrderedDict()
    group_by = group_by_field(filters.get("group_by"))
    for gle in gl_entries:
        # Allow duplication for Sales Invoices
        if group_by == "voucher_no" and filters.get("repeat_sales_invoice"):
            gle_map.setdefault(f"{gle.get(group_by)}-{gle.get('name')}", _dict(totals=get_totals_dict(), entries=[]))
        else:
            gle_map.setdefault(gle.get(group_by), _dict(totals=get_totals_dict(), entries=[]))
    return gle_map

def get_accountwise_gle(filters, accounting_dimensions, gl_entries, gle_map):
	totals = get_totals_dict()
	entries = []
	consolidated_gle = OrderedDict()
	group_by = group_by_field(filters.get("group_by"))
	group_by_voucher_consolidated = filters.get("group_by") == "Group by Voucher (Consolidated)"
	if filters.get("show_net_values_in_party_account"):
		account_type_map = get_account_type_map(filters.get("company"))
	def update_value_in_dict(data, key, gle):
		data[key].debit += gle.debit
		data[key].credit += gle.credit

		data[key].debit_in_account_currency += gle.debit_in_account_currency
		data[key].credit_in_account_currency += gle.credit_in_account_currency

		if filters.get("show_net_values_in_party_account") and account_type_map.get(
			data[key].account
		) in ("Receivable", "Payable"):
			net_value = data[key].debit - data[key].credit
			net_value_in_account_currency = (
				data[key].debit_in_account_currency - data[key].credit_in_account_currency
			)
			if net_value < 0:
				dr_or_cr = "credit"
				rev_dr_or_cr = "debit"
			else:
				dr_or_cr = "debit"
				rev_dr_or_cr = "credit"
			data[key][dr_or_cr] = abs(net_value)
			data[key][dr_or_cr + "_in_account_currency"] = abs(net_value_in_account_currency)
			data[key][rev_dr_or_cr] = 0
			data[key][rev_dr_or_cr + "_in_account_currency"] = 0
		if data[key].against_voucher and gle.against_voucher:
			data[key].against_voucher += ", " + gle.against_voucher
	from_date, to_date = getdate(filters.from_date), getdate(filters.to_date)
	show_opening_entries = filters.get("show_opening_entries")
	for gle in gl_entries:
		group_by_value = gle.get(group_by)
		if gle.posting_date < from_date or (cstr(gle.is_opening) == "Yes" and not show_opening_entries):
			if not group_by_voucher_consolidated:
				update_value_in_dict(gle_map[group_by_value].totals, "opening", gle)
				update_value_in_dict(gle_map[group_by_value].totals, "closing", gle)
			update_value_in_dict(totals, "opening", gle)
			update_value_in_dict(totals, "closing", gle)
		elif gle.posting_date <= to_date:
			if not group_by_voucher_consolidated:
				update_value_in_dict(gle_map[group_by_value].totals, "total", gle)
				update_value_in_dict(gle_map[group_by_value].totals, "closing", gle)
				update_value_in_dict(totals, "total", gle)
				update_value_in_dict(totals, "closing", gle)
				gle_map[group_by_value].entries.append(gle)
			elif group_by_voucher_consolidated:
				keylist = [
					gle.get("voucher_type"),
					gle.get("voucher_no"),
					gle.get("account"),
					gle.get("party_type"),
					gle.get("party"),
				]
				if filters.get("include_dimensions"):
					for dim in accounting_dimensions:
						keylist.append(gle.get(dim))
					keylist.append(gle.get("cost_center"))

				key = tuple(keylist)
				if key not in consolidated_gle:
					consolidated_gle.setdefault(key, gle)
				else:
					update_value_in_dict(consolidated_gle, key, gle)
	for key, value in consolidated_gle.items():
		update_value_in_dict(totals, "total", value)
		update_value_in_dict(totals, "closing", value)
		entries.append(value)
	return totals, entries
def get_account_type_map(company):
	account_type_map = frappe._dict(
		frappe.get_all(
			"Account", fields=["name", "account_type"], filters={"company": company}, as_list=1
		)
	)
	return account_type_map

def get_result_as_list(data, filters):
	balance, balance_in_account_currency = 0, 0
	inv_details = get_supplier_invoice_details()
	for d in data:
		if not d.get("posting_date"):
			balance, balance_in_account_currency = 0, 0
		balance = get_balance(d, balance, "debit", "credit")
		d["balance"] = balance
		d["account_currency"] = filters.account_currency
		d["bill_no"] = inv_details.get(d.get("against_voucher"), "")
	return data

def get_supplier_invoice_details():
	inv_details = {}
	for d in frappe.db.sql(
		""" select name, bill_no from `tabPurchase Invoice`
		where docstatus = 1 and bill_no is not null and bill_no != '' """,
		as_dict=1,
	):
		inv_details[d.name] = d.bill_no
	return inv_details

def get_balance(row, balance, debit_field, credit_field):
	balance += row.get(debit_field, 0) - row.get(credit_field, 0)
	return balance

def get_columns(filters):
	if filters.get("presentation_currency"):
		currency = filters["presentation_currency"]
	else:
		if filters.get("company"):
			currency = get_company_currency(filters["company"])
		else:
			company = get_default_company()
			currency = get_company_currency(company)
	columns = [
		{
			"label": _("GL Entry"),
			"fieldname": "gl_entry",
			"fieldtype": "Link",
			"options": "GL Entry",
			"hidden": 1,
		},
		{"label": _("Posting Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 90},
		{
			"label": _("Account"),
			"fieldname": "account",
			"fieldtype": "Link",
			"options": "Account",
			"width": 180,
		},
		{
			"label": _("Debit ({0})").format(currency),
			"fieldname": "item_amount",
			"fieldtype": "Float",
			"width": 100,
		},
		{
			"label": _("Credit ({0})").format(currency),
			"fieldname": "credit",
			"fieldtype": "Float",
			"width": 100,
		},
		{
			"label": _("Balance ({0})").format(currency),
			"fieldname": "balance",
			"fieldtype": "Float",
			"width": 130,
		},
	]
	columns.extend(
		[
			{"label": _("Voucher Type"), "fieldname": "voucher_type", "width": 120},
			{
				"label": _("Voucher No"),
				"fieldname": "voucher_no",
				"fieldtype": "Dynamic Link",
				"options": "voucher_type",
				"width": 180,
			},
			{
				"label": _("Item Name"),
				"fieldname": "item_name",
				"fieldtype": "Data",
				# "options": "voucher_type",
				"width": 80,
			},
			{
				"label": _("Item Type"),
				"fieldname": "item_type",
				"fieldtype": "Data",
				# "options": "voucher_type",
				"width": 80,
			},
			{
				"label": _("Item Qty"),
				"fieldname": "item_qty",
				"fieldtype": "Float",
				# "options": "voucher_type",
				"width": 80,
			},
			{
				"label": _("Item Rate"),
				"fieldname": "item_rate",
				"fieldtype": "Currency",
				# "options": "voucher_type",
				"width": 80,
			},
			{
				"label": _("Cheque No"),
				"fieldname": "journal_entry_cheque_no",
				"fieldtype": "Data",
				# "options": "voucher_type",
				"width": 80,
			},
			{
				"label": _("Cheque Date"),
				"fieldname": "journal_entry_cheque_date",
				"fieldtype": "Date",
				# "options": "voucher_type",
				"width": 80,
			},
			{"label": _("Against Account"), "fieldname": "against", "width": 120},
			{"label": _("Party Type"), "fieldname": "party_type", "width": 100},
			{"label": _("Party"), "fieldname": "party", "width": 100},
			{"label": _("Project"), "options": "Project", "fieldname": "project", "width": 100},
		]
	)
	if filters.get("include_dimensions"):
		for dim in get_accounting_dimensions(as_list=False):
			columns.append(
				{"label": _(dim.label), "options": dim.label, "fieldname": dim.fieldname, "width": 100}
			)
		columns.append(
			{"label": _("Cost Center"), "options": "Cost Center", "fieldname": "cost_center", "width": 100}
		)
	columns.extend(
		[
			{"label": _("Against Voucher Type"), "fieldname": "against_voucher_type", "width": 100},
			{
				"label": _("Against Voucher"),
				"fieldname": "against_voucher",
				"fieldtype": "Dynamic Link",
				"options": "against_voucher_type",
				"width": 100,
			},
			{"label": _("Supplier Invoice No"), "fieldname": "bill_no", "fieldtype": "Data", "width": 100},
			{"label": _("Remarks"), "fieldname": "remarks", "width": 400},
		]
	)
	return columns


# from collections import OrderedDict

# import frappe
# from frappe import _, _dict
# from frappe.utils import cstr, getdate
# from six import iteritems

# from erpnext import get_company_currency, get_default_company
# from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import (
#     get_accounting_dimensions,
#     get_dimension_with_children,
# )
# from erpnext.accounts.report.financial_statements import get_cost_centers_with_children
# from erpnext.accounts.report.utils import convert_to_presentation_currency, get_currency
# from erpnext.accounts.utils import get_account_currency


# # to cache translations
# TRANSLATIONS = frappe._dict()


# def execute(filters=None):
#     if not filters:
#         return [], []

#     account_details = {}

#     if filters and filters.get("print_in_account_currency") and not filters.get("account"):
#         frappe.throw(_("Select an account to print in account currency"))

#     for acc in frappe.db.sql("""select name, is_group from tabAccount""", as_dict=1):
#         account_details.setdefault(acc.name, acc)

#     if filters.get("party"):
#         filters.party = frappe.parse_json(filters.get("party"))

#     validate_filters(filters, account_details)

#     validate_party(filters)

#     filters = set_account_currency(filters)

#     columns = get_columns(filters)

#     update_translations()

#     res = get_result(filters, account_details)

#     return columns, res


# def update_translations():
#     TRANSLATIONS.update(
#         dict(
#             OPENING=_("Opening"),
#             TOTAL=_("Total"),
#             CLOSING_TOTAL=_("Closing (Opening + Total)"),
#         )
#     )


# def validate_filters(filters, account_details):
#     if not filters.get("company"):
#         frappe.throw(_("{0} is mandatory").format(_("Company")))

#     if not filters.get("from_date") and not filters.get("to_date"):
#         frappe.throw(
#             _("{0} and {1} are mandatory").format(
#                 frappe.bold(_("From Date")), frappe.bold(_("To Date"))
#             )
#         )

#     if filters.get("account"):
#         filters.account = frappe.parse_json(filters.get("account"))
#         for account in filters.account:
#             if not account_details.get(account):
#                 frappe.throw(_("Account {0} does not exist").format(account))

#     if filters.get("account") and filters.get("group_by") == "Group by Account":
#         filters.account = frappe.parse_json(filters.get("account"))
#         for account in filters.account:
#             if account_details[account].is_group == 0:
#                 frappe.throw(
#                     _("Can not filter based on Child Account, if grouped by Account")
#                 )

#     if filters.get("voucher_no") and filters.get("group_by") in [
#         "Group by Voucher"
#     ]:
#         frappe.throw(
#             _("Can not filter based on Voucher No, if grouped by Voucher")
#         )

#     if filters.from_date > filters.to_date:
#         frappe.throw(_("From Date must be before To Date"))

#     if filters.get("project"):
#         filters.project = frappe.parse_json(filters.get("project"))

#     if filters.get("cost_center"):
#         filters.cost_center = frappe.parse_json(filters.get("cost_center"))


# def validate_party(filters):
#     party_type, party = filters.get("party_type"), filters.get("party")

#     if party and party_type:
#         for d in party:
#             if not frappe.db.exists(party_type, d):
#                 frappe.throw(_("Invalid {0}: {1}").format(party_type, d))


# def set_account_currency(filters):
#     if filters.get("account") or (
#         filters.get("party") and len(filters.party) == 1
#     ):
#         filters["company_currency"] = frappe.get_cached_value(
#             "Company", filters.company, "default_currency"
#         )
#         account_currency = None

#         if filters.get("account"):
#             if len(filters.get("account")) == 1:
#                 account_currency = get_account_currency(filters.account[0])
#             else:
#                 currency = get_account_currency(filters.account[0])
#                 is_same_account_currency = True
#                 for account in filters.get("account"):
#                     if get_account_currency(account) != currency:
#                         is_same_account_currency = False
#                         break

#                 if is_same_account_currency:
#                     account_currency = currency

#         elif filters.get("party"):
#             gle_currency = frappe.db.get_value(
#                 "GL Entry",
#                 {
#                     "party_type": filters.party_type,
#                     "party": filters.party[0],
#                     "company": filters.company,
#                 },
#                 "account_currency",
#             )

#             if gle_currency:
#                 account_currency = gle_currency
#             else:
#                 account_currency = (
#                     None
#                     if filters.party_type
#                     in ["Employee", "Student", "Shareholder", "Member"]
#                     else frappe.db.get_value(
#                         filters.party_type, filters.party[0], "default_currency"
#                     )
#                 )

#         filters["account_currency"] = account_currency or filters.company_currency
#         if (
#             filters.account_currency != filters.company_currency
#             and not filters.presentation_currency
#         ):
#             filters.presentation_currency = filters.account_currency

#     return filters


# def get_result(filters, account_details):
#     accounting_dimensions = []
#     if filters.get("include_dimensions"):
#         accounting_dimensions = get_accounting_dimensions()

#     gl_entries = get_gl_entries(filters, accounting_dimensions)

#     data = get_data_with_opening_closing(
#         filters, account_details, accounting_dimensions, gl_entries
#     )

#     result = get_result_as_list(
#         filters, data, account_details, accounting_dimensions
#     )

#     return result


# def get_data_with_opening_closing(
#     filters, account_details, accounting_dimensions, gl_entries
# ):
#     currency_map = get_currency(filters)
#     opening_closing_map = {}
#     if filters.get("show_opening"):
#         opening_closing_map = get_opening_closing_map(
#             filters, account_details, accounting_dimensions
#         )
#     data = OrderedDict()
#     for row in gl_entries:
#         if row.get("is_opening"):
#             continue
#         if row.get("against"):
#             voucher_key = cstr(row.get("against_voucher_type")) + "-" + cstr(
#                 row.get("against_voucher")
#             )
#         else:
#             voucher_key = cstr(row.get("voucher_type")) + "-" + cstr(
#                 row.get("voucher_no")
#             )

#         if voucher_key not in data:
#             data[voucher_key] = get_empty_row(
#                 filters, account_details, accounting_dimensions
#             )

#         set_row_data(data[voucher_key], row, filters, currency_map)

#     for key, row in iteritems(data):
#         if filters.get("show_opening") and key in opening_closing_map:
#             set_opening_closing_values(row, opening_closing_map[key])

#         if filters.get("show_closing"):
#             calculate_closing_values(row)

#     return data


# def get_empty_row(filters, account_details, accounting_dimensions):
#     row = _dict(
#         {
#             "account": _("Total"),
#             "posting_date": None,
#             "debit": 0,
#             "credit": 0,
#             "account_currency": filters.get("account_currency"),
#             "remarks": "",
#             "voucher_type": None,
#             "voucher_no": None,
#         }
#     )
#     for dimension in accounting_dimensions:
#         row[dimension] = ""
#     return row


# def set_opening_closing_values(row, opening_closing_row):
#     for field in ["debit", "credit"]:
#         row[field] = (
#             opening_closing_row[field]
#             if opening_closing_row[field]
#             else row[field]
#         )


# def calculate_closing_values(row):
#     row.debit_in_account_currency = row.debit
#     row.credit_in_account_currency = row.credit


# def get_result_as_list(filters, data, account_details, accounting_dimensions):
#     result = []
#     for row in iteritems(data):
#         result.append(row[1])

#     if filters.get("group_by") == "Group by Voucher":
#         return result

#     if filters.get("group_by") == "Group by Account":
#         result.append(
#             {
#                 "account": _(
#                     "{0} (Total)".format(filters.get("account") or _("Total"))
#                 ),
#                 "debit": sum(
#                     [row.debit for row in result if not row.is_opening]
#                 ),
#                 "credit": sum(
#                     [row.credit for row in result if not row.is_opening]
#                 ),
#                 "debit_in_account_currency": sum(
#                     [row.debit_in_account_currency for row in result]
#                 ),
#                 "credit_in_account_currency": sum(
#                     [row.credit_in_account_currency for row in result]
#                 ),
#             }
#         )

#     return result


# def set_row_data(row, row_data, filters, currency_map):
#     row.update(row_data)

#     if filters.get("print_in_account_currency"):
#         row.debit_in_account_currency = row.debit
#         row.credit_in_account_currency = row.credit

#     if filters.get("presentation_currency"):
#         if currency_map:
#             row.account_currency = currency_map[row.account_currency]

#         row.debit = flt(row.debit) * row.conversion_rate
#         row.credit = flt(row.credit) * row.conversion_rate
#         row.debit_in_account_currency = flt(row.debit_in_account_currency) * row.conversion_rate
#         row.credit_in_account_currency = flt(row.credit_in_account_currency) * row.conversion_rate


# def get_gl_entries(filters, accounting_dimensions):
#     currency_map = get_currency(filters)
#     select_fields = """
#         gl.name as gl_entry, gl.posting_date as posting_date, gl.account, gl.party_type, gl.party,
#         gl.voucher_type, gl.voucher_no, {dimension_fields}
#         gl.cost_center, gl.project,
#         gl.against_voucher_type, gl.against_voucher, gl.account_currency,
#         gl.remarks, gl.against, gl.is_opening, gl.creation,
#         si.name as sales_invoice_name,
#         sii.qty as item_qty,
#         sii.item_name as item_name,
#         sii.rate as item_rate,
#         sii.amount as item_amount,
#         sii.item_type as item_type,
#         je.cheque_no as journal_entry_cheque_no,
#         je.cheque_date as journal_entry_cheque_date
#     """.format(
#         dimension_fields=", ".join(accounting_dimensions) + "," if accounting_dimensions else ""
#     )

#     order_by_statement = "gl.posting_date, gl.creation"

#     distributed_cost_center_query = ""  # Define the variable here

#     if filters and filters.get("cost_center"):
#         select_fields_with_percentage = """
#             , debit*(DCC_allocation.percentage_allocation/100) as debit,
#             credit*(DCC_allocation.percentage_allocation/100) as credit,
#             debit_in_account_currency*(DCC_allocation.percentage_allocation/100) as debit_in_account_currency,
#             credit_in_account_currency*(DCC_allocation.percentage_allocation/100) as credit_in_account_currency
#         """

#         distributed_cost_center_query = """
#             UNION ALL
#             SELECT name as gl_entry,
#                 posting_date,
#                 account,
#                 party_type,
#                 party,
#                 voucher_type,
#                 voucher_no, {dimension_fields}
#                 cost_center, project,
#                 against_voucher_type,
#                 against_voucher,
#                 account_currency,
#                 remarks, against,
#                 is_opening, `tabGL Entry`.creation {select_fields_with_percentage}
#             FROM `tabGL Entry`,
#             (
#                 SELECT parent, sum(percentage_allocation) as percentage_allocation
#                 FROM `tabDistributed Cost Center`
#                 WHERE cost_center IN %(cost_center)s
#                 AND parent NOT IN %(cost_center)s
#                 GROUP BY parent
#             ) as DCC_allocation
#             WHERE company=%(company)s
#             {conditions}
#             AND posting_date <= %(to_date)s
#             AND cost_center = DCC_allocation.parent
#         """.format(
#             dimension_fields=", ".join(accounting_dimensions) if accounting_dimensions else "",
#             select_fields_with_percentage=select_fields_with_percentage,
#             conditions=get_conditions(filters).replace("and cost_center in %(cost_center)s ", ""),
#         )

#     gl_entries = frappe.db.sql(
#         """
#         SELECT {select_fields}
#         FROM `tabGL Entry` gl
#         LEFT JOIN `tabSales Invoice` si ON gl.voucher_no = si.name AND gl.voucher_type = 'Sales Invoice'
#         LEFT JOIN `tabSales Invoice Item` sii ON sii.parent = si.name
#         LEFT JOIN `tabJournal Entry` je ON gl.voucher_no = je.name AND gl.voucher_type = 'Journal Entry'
#         WHERE gl.company=%(company)s {conditions}
        
#         {distributed_cost_center_query}
        
#         ORDER BY {order_by_statement}
#         """.format(
#             select_fields=select_fields,
#             distributed_cost_center_query=distributed_cost_center_query,
#             conditions=get_conditions(filters),
#             order_by_statement=order_by_statement,
#         ),
#         filters,
#         as_dict=1,
#     )

#     return gl_entries


# def get_conditions(filters):
#     conditions = []

#     if filters.get("account"):
#         conditions.append("gl.account in %(account)s")

#     if filters.get("from_date") and filters.get("to_date"):
#         conditions.append("gl.posting_date >= %(from_date)s")
#         conditions.append("gl.posting_date <= %(to_date)s")

#     if filters.get("cost_center"):
#         conditions.append("cost_center in %(cost_center)s")

#     if filters.get("project"):
#         conditions.append("project in %(project)s")

#     if filters.get("party"):
#         conditions.append("party_type in %(party_type)s")
#         conditions.append("party in %(party)s")

#     if filters.get("voucher_no"):
#         conditions.append("voucher_no in %(voucher_no)s")

#     return " and ".join(conditions)


# def get_columns(filters):
#     columns = [
#         _("Posting Date") + ":Date:100",
#         _("Account") + "::120",
#         _("Debit") + ":Currency/currency:120",
#         _("Credit") + ":Currency/currency:120",
#         _("Remarks") + "::200",
#         _("Voucher Type") + "::150",
#         _("Voucher No") + "::100",
#     ]

#     if filters.get("show_opening"):
#         columns += [
#             _("Opening Debit") + ":Currency/currency:120",
#             _("Opening Credit") + ":Currency/currency:120",
#         ]

#     if filters.get("show_closing"):
#         columns += [
#             _("Closing Debit") + ":Currency/currency:120",
#             _("Closing Credit") + ":Currency/currency:120",
#         ]

#     return columns






# # from collections import OrderedDict

# # import frappe
# # from frappe import _, _dict
# # from frappe.utils import cstr, getdate
# # from six import iteritems

# # from erpnext import get_company_currency, get_default_company
# # from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import (
# # 	get_accounting_dimensions,
# # 	get_dimension_with_children,
# # )
# # from erpnext.accounts.report.financial_statements import get_cost_centers_with_children
# # from erpnext.accounts.report.utils import convert_to_presentation_currency, get_currency
# # from erpnext.accounts.utils import get_account_currency

# # # to cache translations
# # TRANSLATIONS = frappe._dict()


# # def execute(filters=None):
# # 	if not filters:
# # 		return [], []

# # 	account_details = {}

# # 	if filters and filters.get("print_in_account_currency") and not filters.get("account"):
# # 		frappe.throw(_("Select an account to print in account currency"))

# # 	for acc in frappe.db.sql("""select name, is_group from tabAccount""", as_dict=1):
# # 		account_details.setdefault(acc.name, acc)

# # 	if filters.get("party"):
# # 		filters.party = frappe.parse_json(filters.get("party"))

# # 	validate_filters(filters, account_details)

# # 	validate_party(filters)

# # 	filters = set_account_currency(filters)

# # 	columns = get_columns(filters)

# # 	update_translations()

# # 	res = get_result(filters, account_details)

# # 	return columns, res


# # def update_translations():
# # 	TRANSLATIONS.update(
# # 		dict(OPENING=_("Opening"), TOTAL=_("Total"), CLOSING_TOTAL=_("Closing (Opening + Total)"))
# # 	)


# # def validate_filters(filters, account_details):
# # 	if not filters.get("company"):
# # 		frappe.throw(_("{0} is mandatory").format(_("Company")))

# # 	if not filters.get("from_date") and not filters.get("to_date"):
# # 		frappe.throw(
# # 			_("{0} and {1} are mandatory").format(frappe.bold(_("From Date")), frappe.bold(_("To Date")))
# # 		)

# # 	if filters.get("account"):
# # 		filters.account = frappe.parse_json(filters.get("account"))
# # 		for account in filters.account:
# # 			if not account_details.get(account):
# # 				frappe.throw(_("Account {0} does not exists").format(account))

# # 	if filters.get("account") and filters.get("group_by") == "Group by Account":
# # 		filters.account = frappe.parse_json(filters.get("account"))
# # 		for account in filters.account:
# # 			if account_details[account].is_group == 0:
# # 				frappe.throw(_("Can not filter based on Child Account, if grouped by Account"))

# # 	if filters.get("voucher_no") and filters.get("group_by") in ["Group by Voucher"]:
# # 		frappe.throw(_("Can not filter based on Voucher No, if grouped by Voucher"))

# # 	if filters.from_date > filters.to_date:
# # 		frappe.throw(_("From Date must be before To Date"))

# # 	if filters.get("project"):
# # 		filters.project = frappe.parse_json(filters.get("project"))

# # 	if filters.get("cost_center"):
# # 		filters.cost_center = frappe.parse_json(filters.get("cost_center"))


# # def validate_party(filters):
# # 	party_type, party = filters.get("party_type"), filters.get("party")

# # 	if party and party_type:
# # 		for d in party:
# # 			if not frappe.db.exists(party_type, d):
# # 				frappe.throw(_("Invalid {0}: {1}").format(party_type, d))


# # def set_account_currency(filters):
# # 	if filters.get("account") or (filters.get("party") and len(filters.party) == 1):
# # 		filters["company_currency"] = frappe.get_cached_value(
# # 			"Company", filters.company, "default_currency"
# # 		)
# # 		account_currency = None

# # 		if filters.get("account"):
# # 			if len(filters.get("account")) == 1:
# # 				account_currency = get_account_currency(filters.account[0])
# # 			else:
# # 				currency = get_account_currency(filters.account[0])
# # 				is_same_account_currency = True
# # 				for account in filters.get("account"):
# # 					if get_account_currency(account) != currency:
# # 						is_same_account_currency = False
# # 						break

# # 				if is_same_account_currency:
# # 					account_currency = currency

# # 		elif filters.get("party"):
# # 			gle_currency = frappe.db.get_value(
# # 				"GL Entry",
# # 				{"party_type": filters.party_type, "party": filters.party[0], "company": filters.company},
# # 				"account_currency",
# # 			)

# # 			if gle_currency:
# # 				account_currency = gle_currency
# # 			else:
# # 				account_currency = (
# # 					None
# # 					if filters.party_type in ["Employee", "Student", "Shareholder", "Member"]
# # 					else frappe.db.get_value(filters.party_type, filters.party[0], "default_currency")
# # 				)

# # 		filters["account_currency"] = account_currency or filters.company_currency
# # 		if filters.account_currency != filters.company_currency and not filters.presentation_currency:
# # 			filters.presentation_currency = filters.account_currency

# # 	return filters


# # def get_result(filters, account_details):
# # 	accounting_dimensions = []
# # 	if filters.get("include_dimensions"):
# # 		accounting_dimensions = get_accounting_dimensions()

# # 	gl_entries = get_gl_entries(filters, accounting_dimensions)

# # 	data = get_data_with_opening_closing(filters, account_details, accounting_dimensions, gl_entries)

# # 	result = get_result_as_list(data, filters)

# # 	return result


# # def get_gl_entries(filters, accounting_dimensions):
# # 	currency_map = get_currency(filters)
# # 	select_fields = """, debit, credit, debit_in_account_currency,
# # 		credit_in_account_currency """

# # 	order_by_statement = "order by posting_date, account, creation"

# # 	if filters.get("include_dimensions"):
# # 		order_by_statement = "order by posting_date, creation"

# # 	if filters.get("group_by") == "Group by Voucher":
# # 		order_by_statement = "order by posting_date, voucher_type, voucher_no"
# # 	if filters.get("group_by") == "Group by Account":
# # 		order_by_statement = "order by account, posting_date, creation"

# # 	if filters.get("include_default_book_entries"):
# # 		filters["company_fb"] = frappe.db.get_value(
# # 			"Company", filters.get("company"), "default_finance_book"
# # 		)

# # 	dimension_fields = ""
# # 	if accounting_dimensions:
# # 		dimension_fields = ", ".join(accounting_dimensions) + ","

# # 	distributed_cost_center_query = ""
# # 	if filters and filters.get("cost_center"):
# # 		select_fields_with_percentage = """, debit*(DCC_allocation.percentage_allocation/100) as debit,
# # 		credit*(DCC_allocation.percentage_allocation/100) as credit,
# # 		debit_in_account_currency*(DCC_allocation.percentage_allocation/100) as debit_in_account_currency,
# # 		credit_in_account_currency*(DCC_allocation.percentage_allocation/100) as credit_in_account_currency """

# # 		distributed_cost_center_query = """
# # 		UNION ALL
# # 		SELECT name as gl_entry,
# # 			posting_date,
# # 			account,
# # 			party_type,
# # 			party,
# # 			voucher_type,
# # 			voucher_no, {dimension_fields}
# # 			cost_center, project,
# # 			against_voucher_type,
# # 			against_voucher,
# # 			account_currency,
# # 			remarks, against,
# # 			is_opening, `tabGL Entry`.creation {select_fields_with_percentage}
# # 		FROM `tabGL Entry`,
# # 		(
# # 			SELECT parent, sum(percentage_allocation) as percentage_allocation
# # 			FROM `tabDistributed Cost Center`
# # 			WHERE cost_center IN %(cost_center)s
# # 			AND parent NOT IN %(cost_center)s
# # 			GROUP BY parent
# # 		) as DCC_allocation
# # 		WHERE company=%(company)s
# # 		{conditions}
# # 		AND posting_date <= %(to_date)s
# # 		AND cost_center = DCC_allocation.parent
# # 		""".format(
# # 			dimension_fields=dimension_fields,
# # 			select_fields_with_percentage=select_fields_with_percentage,
# # 			conditions=get_conditions(filters).replace("and cost_center in %(cost_center)s ", ""),
# # 		)

# # 	gl_entries = frappe.db.sql(
# # 		"""
# # 		select
# # 			gl.name as gl_entry, gl.posting_date as posting_date, gl.account, gl.party_type, gl.party,
# # 			gl.voucher_type, gl.voucher_no, {dimension_fields}
# # 			gl.cost_center, gl.project,
# # 			gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # 			gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # 			si.name as sales_invoice_name,
# # 			sii.qty as item_qty,
# # 			sii.item_name as item_name,
# # 			sii.rate as item_rate,
# # 			sii.amount as item_amount,
# # 			sii.item_type as item_type,
# # 			je.cheque_no as journal_entry_cheque_no,
# # 			je.cheque_date as journal_entry_cheque_date
# # 		from `tabGL Entry` gl
# # 		LEFT JOIN
# # 			`tabSales Invoice` si ON gl.voucher_no = si.name AND gl.voucher_type = 'Sales Invoice'
# # 		LEFT JOIN
# # 			`tabSales Invoice Item` sii ON sii.parent = si.name
# # 		LEFT JOIN
# # 			`tabJournal Entry` je ON gl.voucher_no = je.name AND gl.voucher_type = 'Journal Entry'	
# # 		WHERE
# # 			(gl.voucher_type = 'Sales Invoice' OR gl.voucher_type = 'Journal Entry') AND gl.account = 'Debtors - SL'
# # 			AND gl.company=%(company)s {conditions}
		
# # 		{distributed_cost_center_query}
# # 		{order_by_statement}
# # 		""".format(
# # 			dimension_fields=dimension_fields,
# # 			select_fields=select_fields,
# # 			conditions=new_conditions(filters),
# # 			distributed_cost_center_query=distributed_cost_center_query,
# # 			order_by_statement=order_by_statement,
			
# # 		),
# # 		filters,
# # 		as_dict=1,
# # 	)

# # 	if filters.get("presentation_currency"):
# # 		return convert_to_presentation_currency(gl_entries, currency_map, filters.get("company"))
# # 	else:
# # 		return gl_entries


# # def get_conditions(filters):
# # 	conditions = []

# # 	if filters.get("account"):
# # 		filters.account = get_accounts_with_children(filters.account)
# # 		conditions.append("account in %(account)s")

# # 	if filters.get("cost_center"):
# # 		filters.cost_center = get_cost_centers_with_children(filters.cost_center)
# # 		conditions.append("cost_center in %(cost_center)s")

# # 	if filters.get("voucher_no"):
# # 		conditions.append("voucher_no=%(voucher_no)s")

# # 	if filters.get("group_by") == "Group by Party" and not filters.get("party_type"):
# # 		conditions.append("party_type in ('Customer', 'Supplier')")

# # 	if filters.get("party_type"):
# # 		conditions.append("party_type=%(party_type)s")

# # 	if filters.get("party"):
# # 		conditions.append("party in %(party)s")

# # 	if not (
# # 		filters.get("account")
# # 		or filters.get("party")
# # 		or filters.get("group_by") in ["Group by Account", "Group by Party"]
# # 	):
# # 		conditions.append("posting_date >=%(from_date)s")

# # 	conditions.append("(posting_date <=%(to_date)s or is_opening = 'Yes')")

# # 	if filters.get("project"):
# # 		conditions.append("project in %(project)s")

# # 	if filters.get("finance_book"):
# # 		if filters.get("include_default_book_entries"):
# # 			conditions.append(
# # 				"(finance_book in (%(finance_book)s, %(company_fb)s, '') OR finance_book IS NULL)"
# # 			)
# # 		else:
# # 			conditions.append("finance_book in (%(finance_book)s)")

# # 	if not filters.get("show_cancelled_entries"):
# # 		conditions.append("is_cancelled = 0")

# # 	from frappe.desk.reportview import build_match_conditions

# # 	match_conditions = build_match_conditions("GL Entry")

# # 	if match_conditions:
# # 		conditions.append(match_conditions)

# # 	if filters.get("include_dimensions"):
# # 		accounting_dimensions = get_accounting_dimensions(as_list=False)

# # 		if accounting_dimensions:
# # 			for dimension in accounting_dimensions:
# # 				if not dimension.disabled:
# # 					if filters.get(dimension.fieldname):
# # 						if frappe.get_cached_value("DocType", dimension.document_type, "is_tree"):
# # 							filters[dimension.fieldname] = get_dimension_with_children(
# # 								dimension.document_type, filters.get(dimension.fieldname)
# # 							)
# # 							conditions.append("{0} in %({0})s".format(dimension.fieldname))
# # 						else:
# # 							conditions.append("{0} in (%({0})s)".format(dimension.fieldname))

# # 	return "and {}".format(" and ".join(conditions)) if conditions else ""

# # def new_conditions(filters):
# # 	conditions = []

# # 	if filters.get("account"):
# # 		filters.account = get_accounts_with_children(filters.account)
# # 		conditions.append("gl.account in %(account)s")

# # 	if filters.get("cost_center"):
# # 		filters.cost_center = get_cost_centers_with_children(filters.cost_center)
# # 		conditions.append("gl.cost_center in %(cost_center)s")

# # 	if filters.get("voucher_no"):
# # 		conditions.append("gl.voucher_no=%(voucher_no)s")

# # 	if filters.get("group_by") == "Group by Party" and not filters.get("party_type"):
# # 		conditions.append("gl.party_type in ('Customer', 'Supplier')")

# # 	if filters.get("party_type"):
# # 		conditions.append("gl.party_type=%(party_type)s")

# # 	if filters.get("party"):
# # 		conditions.append("gl.party in %(party)s")

# # 	if not (
# # 		filters.get("account")
# # 		or filters.get("party")
# # 		or filters.get("group_by") in ["Group by Account", "Group by Party"]
# # 	):
# # 		conditions.append("gl.posting_date >=%(from_date)s")

# # 	conditions.append("(gl.posting_date <=%(to_date)s or gl.is_opening = 'Yes')")

# # 	if filters.get("project"):
# # 		conditions.append("gl.project in %(project)s")

# # 	if filters.get("finance_book"):
# # 		if filters.get("include_default_book_entries"):
# # 			conditions.append(
# # 				"(gl.finance_book in (%(finance_book)s, %(company_fb)s, '') OR finance_book IS NULL)"
# # 			)
# # 		else:
# # 			conditions.append("gl.finance_book in (%(finance_book)s)")

# # 	if not filters.get("show_cancelled_entries"):
# # 		conditions.append("gl.is_cancelled = 0")

# # 	from frappe.desk.reportview import build_match_conditions

# # 	match_conditions = build_match_conditions("GL Entry")

# # 	if match_conditions:
# # 		conditions.append(match_conditions)

# # 	if filters.get("include_dimensions"):
# # 		accounting_dimensions = get_accounting_dimensions(as_list=False)

# # 		if accounting_dimensions:
# # 			for dimension in accounting_dimensions:
# # 				if not dimension.disabled:
# # 					if filters.get(dimension.fieldname):
# # 						if frappe.get_cached_value("DocType", dimension.document_type, "is_tree"):
# # 							filters[dimension.fieldname] = get_dimension_with_children(
# # 								dimension.document_type, filters.get(dimension.fieldname)
# # 							)
# # 							conditions.append("{0} in %({0})s".format(dimension.fieldname))
# # 						else:
# # 							conditions.append("{0} in (%({0})s)".format(dimension.fieldname))

# # 	return "and {}".format(" and ".join(conditions)) if conditions else ""

# # def get_accounts_with_children(accounts):
# # 	if not isinstance(accounts, list):
# # 		accounts = [d.strip() for d in accounts.strip().split(",") if d]

# # 	all_accounts = []
# # 	for d in accounts:
# # 		if frappe.db.exists("Account", d):
# # 			lft, rgt = frappe.db.get_value("Account", d, ["lft", "rgt"])
# # 			children = frappe.get_all("Account", filters={"lft": [">=", lft], "rgt": ["<=", rgt]})
# # 			all_accounts += [c.name for c in children]
# # 		else:
# # 			frappe.throw(_("Account: {0} does not exist").format(d))

# # 	return list(set(all_accounts))


# # def get_data_with_opening_closing(filters, account_details, accounting_dimensions, gl_entries):
# # 	data = []

# # 	gle_map = initialize_gle_map(gl_entries, filters)

# # 	totals, entries = get_accountwise_gle(filters, accounting_dimensions, gl_entries, gle_map)

# # 	# Opening for filtered account
# # 	data.append(totals.opening)

# # 	if filters.get("group_by") != "Group by Voucher (Consolidated)":
# # 		for acc, acc_dict in iteritems(gle_map):
# # 			# acc
# # 			if acc_dict.entries:
# # 				# opening
# # 				data.append({})
# # 				if filters.get("group_by") != "Group by Voucher":
# # 					data.append(acc_dict.totals.opening)

# # 				data += acc_dict.entries

# # 				# totals
# # 				data.append(acc_dict.totals.total)

# # 				# closing
# # 				if filters.get("group_by") != "Group by Voucher":
# # 					data.append(acc_dict.totals.closing)
# # 		data.append({})
# # 	else:
# # 		data += entries

# # 	# totals
# # 	data.append(totals.total)

# # 	# closing
# # 	data.append(totals.closing)

# # 	return data


# # def get_totals_dict():
# # 	def _get_debit_credit_dict(label):
# # 		return _dict(
# # 			account="'{0}'".format(label),
# # 			debit=0.0,
# # 			credit=0.0,
# # 			debit_in_account_currency=0.0,
# # 			credit_in_account_currency=0.0,
# # 		)

# # 	return _dict(
# # 		opening=_get_debit_credit_dict(TRANSLATIONS.OPENING),
# # 		total=_get_debit_credit_dict(TRANSLATIONS.TOTAL),
# # 		closing=_get_debit_credit_dict(TRANSLATIONS.CLOSING_TOTAL),
# # 	)


# # def group_by_field(group_by):
# # 	if group_by == "Group by Party":
# # 		return "party"
# # 	elif group_by in ["Group by Voucher (Consolidated)", "Group by Account"]:
# # 		return "account"
# # 	else:
# # 		return "voucher_no"


# # def initialize_gle_map(gl_entries, filters):
# # 	gle_map = OrderedDict()
# # 	group_by = group_by_field(filters.get("group_by"))

# # 	for gle in gl_entries:
# # 		gle_map.setdefault(gle.get(group_by), _dict(totals=get_totals_dict(), entries=[]))
# # 	return gle_map


# # def get_accountwise_gle(filters, accounting_dimensions, gl_entries, gle_map):
# # 	totals = get_totals_dict()
# # 	entries = []
# # 	consolidated_gle = OrderedDict()
# # 	group_by = group_by_field(filters.get("group_by"))
# # 	group_by_voucher_consolidated = filters.get("group_by") == "Group by Voucher (Consolidated)"

# # 	if filters.get("show_net_values_in_party_account"):
# # 		account_type_map = get_account_type_map(filters.get("company"))

# # 	def update_value_in_dict(data, key, gle):
# # 		data[key].debit += gle.debit
# # 		data[key].credit += gle.credit

# # 		data[key].debit_in_account_currency += gle.debit_in_account_currency
# # 		data[key].credit_in_account_currency += gle.credit_in_account_currency

# # 		if filters.get("show_net_values_in_party_account") and account_type_map.get(
# # 			data[key].account
# # 		) in ("Receivable", "Payable"):
# # 			net_value = data[key].debit - data[key].credit
# # 			net_value_in_account_currency = (
# # 				data[key].debit_in_account_currency - data[key].credit_in_account_currency
# # 			)

# # 			if net_value < 0:
# # 				dr_or_cr = "credit"
# # 				rev_dr_or_cr = "debit"
# # 			else:
# # 				dr_or_cr = "debit"
# # 				rev_dr_or_cr = "credit"

# # 			data[key][dr_or_cr] = abs(net_value)
# # 			data[key][dr_or_cr + "_in_account_currency"] = abs(net_value_in_account_currency)
# # 			data[key][rev_dr_or_cr] = 0
# # 			data[key][rev_dr_or_cr + "_in_account_currency"] = 0

# # 		if data[key].against_voucher and gle.against_voucher:
# # 			data[key].against_voucher += ", " + gle.against_voucher

# # 	from_date, to_date = getdate(filters.from_date), getdate(filters.to_date)
# # 	show_opening_entries = filters.get("show_opening_entries")

# # 	for gle in gl_entries:
# # 		group_by_value = gle.get(group_by)

# # 		if gle.posting_date < from_date or (cstr(gle.is_opening) == "Yes" and not show_opening_entries):
# # 			if not group_by_voucher_consolidated:
# # 				update_value_in_dict(gle_map[group_by_value].totals, "opening", gle)
# # 				update_value_in_dict(gle_map[group_by_value].totals, "closing", gle)

# # 			update_value_in_dict(totals, "opening", gle)
# # 			update_value_in_dict(totals, "closing", gle)

# # 		elif gle.posting_date <= to_date:
# # 			if not group_by_voucher_consolidated:
# # 				update_value_in_dict(gle_map[group_by_value].totals, "total", gle)
# # 				update_value_in_dict(gle_map[group_by_value].totals, "closing", gle)
# # 				update_value_in_dict(totals, "total", gle)
# # 				update_value_in_dict(totals, "closing", gle)

# # 				gle_map[group_by_value].entries.append(gle)

# # 			elif group_by_voucher_consolidated:
# # 				keylist = [
# # 					gle.get("voucher_type"),
# # 					gle.get("voucher_no"),
# # 					gle.get("account"),
# # 					gle.get("party_type"),
# # 					gle.get("party"),
# # 				]
# # 				if filters.get("include_dimensions"):
# # 					for dim in accounting_dimensions:
# # 						keylist.append(gle.get(dim))
# # 					keylist.append(gle.get("cost_center"))

# # 				key = tuple(keylist)
# # 				if key not in consolidated_gle:
# # 					consolidated_gle.setdefault(key, gle)
# # 				else:
# # 					update_value_in_dict(consolidated_gle, key, gle)

# # 	for key, value in consolidated_gle.items():
# # 		update_value_in_dict(totals, "total", value)
# # 		update_value_in_dict(totals, "closing", value)
# # 		entries.append(value)

# # 	return totals, entries


# # def get_account_type_map(company):
# # 	account_type_map = frappe._dict(
# # 		frappe.get_all(
# # 			"Account", fields=["name", "account_type"], filters={"company": company}, as_list=1
# # 		)
# # 	)

# # 	return account_type_map


# # def get_result_as_list(data, filters):
# # 	balance, balance_in_account_currency = 0, 0
# # 	inv_details = get_supplier_invoice_details()

# # 	for d in data:
# # 		if not d.get("posting_date"):
# # 			balance, balance_in_account_currency = 0, 0

# # 		balance = get_balance(d, balance, "debit", "credit")
# # 		d["balance"] = balance

# # 		d["account_currency"] = filters.account_currency
# # 		d["bill_no"] = inv_details.get(d.get("against_voucher"), "")

# # 	return data


# # def get_supplier_invoice_details():
# # 	inv_details = {}
# # 	for d in frappe.db.sql(
# # 		""" select name, bill_no from `tabPurchase Invoice`
# # 		where docstatus = 1 and bill_no is not null and bill_no != '' """,
# # 		as_dict=1,
# # 	):
# # 		inv_details[d.name] = d.bill_no

# # 	return inv_details


# # def get_balance(row, balance, debit_field, credit_field):
# # 	balance += row.get(debit_field, 0) - row.get(credit_field, 0)

# # 	return balance


# # def get_columns(filters):
# # 	if filters.get("presentation_currency"):
# # 		currency = filters["presentation_currency"]
# # 	else:
# # 		if filters.get("company"):
# # 			currency = get_company_currency(filters["company"])
# # 		else:
# # 			company = get_default_company()
# # 			currency = get_company_currency(company)

# # 	columns = [
# # 		{
# # 			"label": _("GL Entry"),
# # 			"fieldname": "gl_entry",
# # 			"fieldtype": "Link",
# # 			"options": "GL Entry",
# # 			"hidden": 1,
# # 		},
# # 		{"label": _("Posting Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 90},
# # 		{
# # 			"label": _("Account"),
# # 			"fieldname": "account",
# # 			"fieldtype": "Link",
# # 			"options": "Account",
# # 			"width": 180,
# # 		},
# # 		{
# # 			"label": _("Debit ({0})").format(currency),
# # 			"fieldname": "debit",
# # 			"fieldtype": "Float",
# # 			"width": 100,
# # 		},
# # 		{
# # 			"label": _("Credit ({0})").format(currency),
# # 			"fieldname": "credit",
# # 			"fieldtype": "Float",
# # 			"width": 100,
# # 		},
# # 		{
# # 			"label": _("Balance ({0})").format(currency),
# # 			"fieldname": "balance",
# # 			"fieldtype": "Float",
# # 			"width": 130,
# # 		},
# # 	]

# # 	columns.extend(
# # 		[
# # 			{"label": _("Voucher Type"), "fieldname": "voucher_type", "width": 120},
# # 			{
# # 				"label": _("Voucher No"),
# # 				"fieldname": "voucher_no",
# # 				"fieldtype": "Dynamic Link",
# # 				"options": "voucher_type",
# # 				"width": 180,
# # 			},
# # 			{
# # 				"label": _("Item Name"),
# # 				"fieldname": "item_name",
# # 				"fieldtype": "Data",
# # 				# "options": "voucher_type",
# # 				"width": 80,
# # 			},
# # 			{
# # 				"label": _("Item Type"),
# # 				"fieldname": "item_type",
# # 				"fieldtype": "Data",
# # 				# "options": "voucher_type",
# # 				"width": 80,
# # 			},
# # 			{
# # 				"label": _("Item Qty"),
# # 				"fieldname": "item_qty",
# # 				"fieldtype": "Float",
# # 				# "options": "voucher_type",
# # 				"width": 80,
# # 			},
# # 			{
# # 				"label": _("Item Rate"),
# # 				"fieldname": "item_rate",
# # 				"fieldtype": "Currency",
# # 				# "options": "voucher_type",
# # 				"width": 80,
# # 			},
# # 			{
# # 				"label": _("Cheque No"),
# # 				"fieldname": "journal_entry_cheque_no",
# # 				"fieldtype": "Data",
# # 				# "options": "voucher_type",
# # 				"width": 80,
# # 			},
# # 			{
# # 				"label": _("Cheque Date"),
# # 				"fieldname": "journal_entry_cheque_date",
# # 				"fieldtype": "Date",
# # 				# "options": "voucher_type",
# # 				"width": 80,
# # 			},
# # 			{"label": _("Against Account"), "fieldname": "against", "width": 120},
# # 			{"label": _("Party Type"), "fieldname": "party_type", "width": 100},
# # 			{"label": _("Party"), "fieldname": "party", "width": 100},
# # 			{"label": _("Project"), "options": "Project", "fieldname": "project", "width": 100},
# # 		]
# # 	)

# # 	if filters.get("include_dimensions"):
# # 		for dim in get_accounting_dimensions(as_list=False):
# # 			columns.append(
# # 				{"label": _(dim.label), "options": dim.label, "fieldname": dim.fieldname, "width": 100}
# # 			)
# # 		columns.append(
# # 			{"label": _("Cost Center"), "options": "Cost Center", "fieldname": "cost_center", "width": 100}
# # 		)

# # 	columns.extend(
# # 		[
# # 			{"label": _("Against Voucher Type"), "fieldname": "against_voucher_type", "width": 100},
# # 			{
# # 				"label": _("Against Voucher"),
# # 				"fieldname": "against_voucher",
# # 				"fieldtype": "Dynamic Link",
# # 				"options": "against_voucher_type",
# # 				"width": 100,
# # 			},
# # 			{"label": _("Supplier Invoice No"), "fieldname": "bill_no", "fieldtype": "Data", "width": 100},
# # 			{"label": _("Remarks"), "fieldname": "remarks", "width": 400},
# # 		]
# # 	)

# # 	return columns




# # # # import frappe


# # # # Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
# # # # License: GNU General Public License v3. See license.txt


# # # from collections import OrderedDict

# # # import frappe
# # # from frappe import _, _dict
# # # from frappe.utils import cstr, getdate
# # # from six import iteritems

# # # from erpnext import get_company_currency, get_default_company
# # # from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import (
# # # 	get_accounting_dimensions,
# # # 	get_dimension_with_children,
# # # )
# # # from erpnext.accounts.report.financial_statements import get_cost_centers_with_children
# # # from erpnext.accounts.report.utils import convert_to_presentation_currency, get_currency
# # # from erpnext.accounts.utils import get_account_currency

# # # # to cache translations
# # # TRANSLATIONS = frappe._dict()


# # # def execute(filters=None):
# # # 	if not filters:
# # # 		return [], []

# # # 	account_details = {}

# # # 	if filters and filters.get("print_in_account_currency") and not filters.get("account"):
# # # 		frappe.throw(_("Select an account to print in account currency"))

# # # 	for acc in frappe.db.sql("""select name, is_group from tabAccount""", as_dict=1):
# # # 		account_details.setdefault(acc.name, acc)

# # # 	if filters.get("party"):
# # # 		filters.party = frappe.parse_json(filters.get("party"))

# # # 	validate_filters(filters, account_details)

# # # 	validate_party(filters)

# # # 	filters = set_account_currency(filters)

# # # 	columns = get_columns(filters)

# # # 	update_translations()

# # # 	res = get_result(filters, account_details)

# # # 	return columns, res


# # # def update_translations():
# # # 	TRANSLATIONS.update(
# # # 		dict(OPENING=_("Opening"), TOTAL=_("Total"), CLOSING_TOTAL=_("Closing (Opening + Total)"))
# # # 	)


# # # def validate_filters(filters, account_details):
# # # 	if not filters.get("company"):
# # # 		frappe.throw(_("{0} is mandatory").format(_("Company")))

# # # 	if not filters.get("from_date") and not filters.get("to_date"):
# # # 		frappe.throw(
# # # 			_("{0} and {1} are mandatory").format(frappe.bold(_("From Date")), frappe.bold(_("To Date")))
# # # 		)

# # # 	if filters.get("account"):
# # # 		filters.account = frappe.parse_json(filters.get("account"))
# # # 		for account in filters.account:
# # # 			if not account_details.get(account):
# # # 				frappe.throw(_("Account {0} does not exists").format(account))

# # # 	if filters.get("account") and filters.get("group_by") == "Group by Account":
# # # 		filters.account = frappe.parse_json(filters.get("account"))
# # # 		for account in filters.account:
# # # 			if account_details[account].is_group == 0:
# # # 				frappe.throw(_("Can not filter based on Child Account, if grouped by Account"))

# # # 	if filters.get("voucher_no") and filters.get("group_by") in ["Group by Voucher"]:
# # # 		frappe.throw(_("Can not filter based on Voucher No, if grouped by Voucher"))

# # # 	if filters.from_date > filters.to_date:
# # # 		frappe.throw(_("From Date must be before To Date"))

# # # 	if filters.get("project"):
# # # 		filters.project = frappe.parse_json(filters.get("project"))

# # # 	if filters.get("cost_center"):
# # # 		filters.cost_center = frappe.parse_json(filters.get("cost_center"))


# # # def validate_party(filters):
# # # 	party_type, party = filters.get("party_type"), filters.get("party")

# # # 	if party and party_type:
# # # 		for d in party:
# # # 			if not frappe.db.exists(party_type, d):
# # # 				frappe.throw(_("Invalid {0}: {1}").format(party_type, d))


# # # def set_account_currency(filters):
# # # 	if filters.get("account") or (filters.get("party") and len(filters.party) == 1):
# # # 		filters["company_currency"] = frappe.get_cached_value(
# # # 			"Company", filters.company, "default_currency"
# # # 		)
# # # 		account_currency = None

# # # 		if filters.get("account"):
# # # 			if len(filters.get("account")) == 1:
# # # 				account_currency = get_account_currency(filters.account[0])
# # # 			else:
# # # 				currency = get_account_currency(filters.account[0])
# # # 				is_same_account_currency = True
# # # 				for account in filters.get("account"):
# # # 					if get_account_currency(account) != currency:
# # # 						is_same_account_currency = False
# # # 						break

# # # 				if is_same_account_currency:
# # # 					account_currency = currency

# # # 		elif filters.get("party"):
# # # 			gle_currency = frappe.db.get_value(
# # # 				"GL Entry",
# # # 				{"party_type": filters.party_type, "party": filters.party[0], "company": filters.company},
# # # 				"account_currency",
# # # 			)

# # # 			if gle_currency:
# # # 				account_currency = gle_currency
# # # 			else:
# # # 				account_currency = (
# # # 					None
# # # 					if filters.party_type in ["Employee", "Student", "Shareholder", "Member"]
# # # 					else frappe.db.get_value(filters.party_type, filters.party[0], "default_currency")
# # # 				)

# # # 		filters["account_currency"] = account_currency or filters.company_currency
# # # 		if filters.account_currency != filters.company_currency and not filters.presentation_currency:
# # # 			filters.presentation_currency = filters.account_currency

# # # 	return filters


# # # def get_result(filters, account_details):
# # # 	accounting_dimensions = []
# # # 	if filters.get("include_dimensions"):
# # # 		accounting_dimensions = get_accounting_dimensions()

# # # 	gl_entries = get_gl_entries(filters, accounting_dimensions, filters.get("voucher"))

# # # 	data = get_data_with_opening_closing(filters, account_details, accounting_dimensions, gl_entries)

# # # 	result = get_result_as_list(data, filters)

# # # 	return result







# # # def get_gl_entries(filters, accounting_dimensions, voucher_filter=None):
# # #     currency_map = get_currency(filters)
# # #     select_fields = """, debit, credit, debit_in_account_currency,
# # #         credit_in_account_currency """

# # #     order_by_statement = "order by posting_date, account, creation"

# # #     if filters.get("include_dimensions"):
# # #         order_by_statement = "order by posting_date, creation"

# # #     voucher_condition = f"AND gl.voucher_type = '{voucher_filter}'" if voucher_filter else ""

# # #     if filters.get("group_by") == "Group by Voucher":
# # #         order_by_statement = "order by posting_date, voucher_type, voucher_no"
# # #     if filters.get("group_by") == "Group by Account":
# # #         order_by_statement = "order by account, posting_date, creation"

# # #     if filters.get("include_default_book_entries"):
# # #         filters["company_fb"] = frappe.db.get_value(
# # #             "Company", filters.get("company"), "default_finance_book"
# # #         )

# # #     dimension_fields = ""
# # #     if accounting_dimensions:
# # #         dimension_fields = ", ".join(accounting_dimensions) + ","

# # #     distributed_cost_center_query = ""
# # #     if filters and filters.get("cost_center"):
# # #         select_fields_with_percentage = """, debit*(DCC_allocation.percentage_allocation/100) as debit,
# # #         credit*(DCC_allocation.percentage_allocation/100) as credit,
# # #         debit_in_account_currency*(DCC_allocation.percentage_allocation/100) as debit_in_account_currency,
# # #         credit_in_account_currency*(DCC_allocation.percentage_allocation/100) as credit_in_account_currency """

# # #         distributed_cost_center_query = """
# # #         UNION ALL
# # #         SELECT name as gl_entry,
# # #             gl.posting_date,
# # #             gl.account,
# # #             gl.party_type,
# # #             gl.party,
# # #             gl.voucher_type,
# # #             gl.voucher_no, {dimension_fields}
# # #             gl.cost_center, gl.project,
# # #             gl.against_voucher_type,
# # #             gl.against_voucher,
# # #             gl.account_currency,
# # #             gl.remarks, gl.against,
# # #             gl.is_opening, `tabGL Entry`.creation gl {select_fields_with_percentage}
# # #         FROM `tabGL Entry`,
# # #         (
# # #             SELECT parent, sum(percentage_allocation) as percentage_allocation
# # #             FROM `tabDistributed Cost Center`
# # #             WHERE cost_center IN %(cost_center)s
# # #             AND parent NOT IN %(cost_center)s
# # #             GROUP BY parent
# # #         ) as DCC_allocation
# # #         WHERE company=%(company)s
# # #         {conditions}
# # #         AND posting_date <= %(to_date)s
# # #         AND cost_center = DCC_allocation.parent
# # #         """.format(
# # #             dimension_fields=dimension_fields,
# # #             select_fields_with_percentage=select_fields_with_percentage,
# # #             conditions=get_conditions(filters).replace("and cost_center in %(cost_center)s ", ""),
# # #         )


# # #     if filters.get("voucher") == "All":
# # #         gl_entries = frappe.db.sql(
# # #             """
# # #             select
# # #                 gl.name as gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # #                 gl.voucher_type, gl.voucher_no, {dimension_fields}
# # #                 gl.cost_center, gl.project,
# # #                 gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # #                 gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # #                 si.name as sales_invoice_name,
# # #     			sii.qty as item_qty,
# # #     			sii.item_name as item_name,
# # #     			sii.rate as item_rate,
# # #     			sii.amount as item_amount,
# # # 				sii.item_type as item_type
# # #             from `tabGL Entry` gl
# # #             LEFT JOIN
# # #     			`tabSales Invoice` si ON gl.voucher_no = si.name AND gl.voucher_type = 'Sales Invoice' AND gl.account = 'Debtors - SL'
# # # 			LEFT JOIN
# # #     			`tabSales Invoice Item` sii ON sii.parent = si.name
# # # 			WHERE
# # #     			(gl.voucher_type = 'Sales Invoice' AND gl.account = 'Debtors - SL')
# # #     			OR
# # #     			(gl.voucher_type = 'Journal Entry' AND gl.account = 'Debtors - SL') AND gl.company=%(company)s
            
# # #             {distributed_cost_center_query}
# # #             {order_by_statement}
# # #             """.format(
# # #                 dimension_fields=dimension_fields,
# # #                 select_fields=select_fields,
# # #                 conditions=get_conditions(filters),
# # #                 distributed_cost_center_query=distributed_cost_center_query,
# # #                 order_by_statement=order_by_statement,
# # #                 voucher_condition=voucher_condition,
# # #             ),
# # #             filters,
# # #             as_dict=1,
# # #         )
# # #     elif filters.get("voucher") == "Journal Entry":
# # #         gl_entries = frappe.db.sql(
# # #             """
# # #             select
# # #                 gl.name AS gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # #                 gl.voucher_type, gl.voucher_no, {dimension_fields}
# # #                 gl.cost_center, gl.project,
# # #                 gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # #                 gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields}	
# # #             FROM `tabGL Entry` gl
# # #             WHERE gl.voucher_type = "Journal Entry" AND gl.account = "Debtors - SL" AND gl.company=%(company)s 
# # #             {distributed_cost_center_query}
# # #             {order_by_statement}
# # #             """.format(
# # #                 dimension_fields=dimension_fields,
# # #                 select_fields=select_fields,
# # #                 conditions=get_conditions(filters),
# # #                 distributed_cost_center_query=distributed_cost_center_query,
# # #                 order_by_statement=order_by_statement,
# # #             ),
# # #             filters,
# # #             as_dict=1,
# # #         )
# # #     elif filters.get("voucher") == "Sales Invoice":
# # #         gl_entries = frappe.db.sql(
# # #             """
# # #             select
# # #                 gl.name as gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # #                 gl.voucher_type, gl.voucher_no, {dimension_fields}
# # #                 gl.cost_center, gl.project,
# # #                 gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # #                 gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # #                 sii.qty as item_qty, sii.item_type as item_type, sii.item_name as item_name, sii.rate as item_rate, sii.amount as item_amount
# # #             from `tabGL Entry` gl
# # #             left join `tabSales Invoice` si on si.name = gl.voucher_no
# # #             left join `tabSales Invoice Item` sii on sii.parent = si.name
# # #             where gl.voucher_type = "Sales Invoice" AND gl.account = "Debtors - SL" AND gl.company=%(company)s
# # #             {voucher_condition}
# # #             {distributed_cost_center_query}
# # #             {order_by_statement}
# # #             """.format(
# # #                 dimension_fields=dimension_fields,
# # #                 select_fields=select_fields,
# # #                 conditions=get_conditions(filters),
# # #                 distributed_cost_center_query=distributed_cost_center_query,
# # #                 order_by_statement=order_by_statement,
# # #                 voucher_condition=voucher_condition,
# # #             ),
# # #             filters,
# # #             as_dict=1,
# # #         )	
# # #     else:
# # #         # Handle other voucher types or raise an exception if needed
# # #         raise frappe.ValidationError(_("Invalid voucher type specified"))

# # #     if filters.get("presentation_currency"):
# # #         return convert_to_presentation_currency(gl_entries, currency_map, filters.get("company"))
# # #     else:
# # #         return gl_entries




# # # # def get_gl_entries(filters, accounting_dimensions, voucher_filter=None):
# # # #     currency_map = get_currency(filters)
# # # #     select_fields = """, debit, credit, debit_in_account_currency,
# # # #         credit_in_account_currency """

# # # #     order_by_statement = "order by posting_date, account, creation"

# # # #     if filters.get("include_dimensions"):
# # # #         order_by_statement = "order by posting_date, creation"

# # # #     voucher_condition = f"AND gl.voucher_type = '{voucher_filter}'" if voucher_filter else ""

# # # #     if filters.get("group_by") == "Group by Voucher":
# # # #         order_by_statement = "order by posting_date, voucher_type, voucher_no"
# # # #     if filters.get("group_by") == "Group by Account":
# # # #         order_by_statement = "order by account, posting_date, creation"

# # # #     if filters.get("include_default_book_entries"):
# # # #         filters["company_fb"] = frappe.db.get_value(
# # # #             "Company", filters.get("company"), "default_finance_book"
# # # #         )

# # # #     dimension_fields = ""
# # # #     if accounting_dimensions:
# # # #         dimension_fields = ", ".join(accounting_dimensions) + ","

# # # #     distributed_cost_center_query = ""
# # # #     if filters and filters.get("cost_center"):
# # # #         select_fields_with_percentage = """, debit*(DCC_allocation.percentage_allocation/100) as debit,
# # # #         credit*(DCC_allocation.percentage_allocation/100) as credit,
# # # #         debit_in_account_currency*(DCC_allocation.percentage_allocation/100) as debit_in_account_currency,
# # # #         credit_in_account_currency*(DCC_allocation.percentage_allocation/100) as credit_in_account_currency """

# # # #         distributed_cost_center_query = """
# # # #         UNION ALL
# # # #         SELECT name as gl_entry,
# # # #             gl.posting_date,
# # # #             gl.account,
# # # #             gl.party_type,
# # # #             gl.party,
# # # #             gl.voucher_type,
# # # #             gl.voucher_no, {dimension_fields}
# # # #             gl.cost_center, gl.project,
# # # #             gl.against_voucher_type,
# # # #             gl.against_voucher,
# # # #             gl.account_currency,
# # # #             gl.remarks, gl.against,
# # # #             gl.is_opening, `tabGL Entry`.creation gl {select_fields_with_percentage}
# # # #         FROM `tabGL Entry`,
# # # #         (
# # # #             SELECT parent, sum(percentage_allocation) as percentage_allocation
# # # #             FROM `tabDistributed Cost Center`
# # # #             WHERE cost_center IN %(cost_center)s
# # # #             AND parent NOT IN %(cost_center)s
# # # #             GROUP BY parent
# # # #         ) as DCC_allocation
# # # #         WHERE company=%(company)s
# # # #         {conditions}
# # # #         AND posting_date <= %(to_date)s
# # # #         AND cost_center = DCC_allocation.parent
# # # #         """.format(
# # # #             dimension_fields=dimension_fields,
# # # #             select_fields_with_percentage=select_fields_with_percentage,
# # # #             conditions=get_conditions(filters).replace("and cost_center in %(cost_center)s ", ""),
# # # #         )


# # # #     if filters.get("voucher") == "Sales Invoice":
# # # #         gl_entries = frappe.db.sql(
# # # #             """
# # # #             select
# # # #                 gl.name as gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # # #                 gl.voucher_type, gl.voucher_no, {dimension_fields}
# # # #                 gl.cost_center, gl.project,
# # # #                 gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # # #                 gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # # #                 sii.qty as item_qty, sii.item_name as item_name, sii.rate as item_rate, sii.amount as item_amount
# # # #             from `tabGL Entry` gl
# # # #             left join `tabSales Invoice` si on si.name = gl.voucher_no
# # # #             left join `tabSales Invoice Item` sii on sii.parent = si.name
# # # #             where gl.voucher_type = "Sales Invoice" AND gl.account = "1310 - Debtors - TC" AND gl.company=%(company)s
# # # #             {voucher_condition}
# # # #             {distributed_cost_center_query}
# # # #             {order_by_statement}
# # # #             """.format(
# # # #                 dimension_fields=dimension_fields,
# # # #                 select_fields=select_fields,
# # # #                 conditions=get_conditions(filters),
# # # #                 distributed_cost_center_query=distributed_cost_center_query,
# # # #                 order_by_statement=order_by_statement,
# # # #                 voucher_condition=voucher_condition,
# # # #             ),
# # # #             filters,
# # # #             as_dict=1,
# # # #         )
# # # #     elif filters.get("voucher") == "Journal Entry":
# # # #         gl_entries = frappe.db.sql(
# # # #             """
# # # #             select
# # # #                 gl.name AS gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # # #                 gl.voucher_type, gl.voucher_no, {dimension_fields}
# # # #                 gl.cost_center, gl.project,
# # # #                 gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # # #                 gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # # #                 NULL AS item_qty, NULL AS item_name, NULL AS item_type, NULL AS item_rate, NULL AS item_amount
# # # #             FROM `tabGL Entry` gl
# # # #             WHERE gl.voucher_type = "Journal Entry" AND gl.company=%(company)s 
# # # #             {distributed_cost_center_query}
# # # #             {order_by_statement}
# # # #             """.format(
# # # #                 dimension_fields=dimension_fields,
# # # #                 select_fields=select_fields,
# # # #                 conditions=get_conditions(filters),
# # # #                 distributed_cost_center_query=distributed_cost_center_query,
# # # #                 order_by_statement=order_by_statement,
# # # #             ),
# # # #             filters,
# # # #             as_dict=1,
# # # #         )
# # # # 	elif filters.get("voucher") == "All":
# # # # 		gl_entries = frappe.db.sql(
# # # # 			"""
# # # # 			SELECT
# # # # 				gl.name AS gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # # # 				gl.voucher_type, gl.voucher_no, {dimension_fields}
# # # # 				gl.cost_center, gl.project,
# # # # 				gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # # # 				gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # # # 				sii.qty AS item_qty, sii.item_name AS item_name, sii.item_type AS item_type, sii.rate AS item_rate, sii.amount AS item_amount
# # # # 			FROM `tabGL Entry` gl
# # # # 			LEFT JOIN `tabSales Invoice` si ON si.name = gl.voucher_no
# # # # 			LEFT JOIN `tabSales Invoice Item` sii ON sii.parent = si.name
# # # # 			WHERE (gl.voucher_type = "Sales Invoice" OR gl.voucher_type = "Journal Entry") AND gl.company=%(company)s 
# # # # 			{voucher_condition}
# # # # 			{distributed_cost_center_query}
# # # # 			{order_by_statement}

# # # # 			UNION

# # # # 			SELECT
# # # # 				gl.name AS gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # # # 				gl.voucher_type, gl.voucher_no, {dimension_fields}
# # # # 				gl.cost_center, gl.project,
# # # # 				gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # # # 				gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # # # 				NULL AS item_qty, NULL AS item_name, NULL AS item_type, NULL AS item_rate, NULL AS item_amount
# # # # 			FROM `tabGL Entry` gl
# # # # 			WHERE (gl.voucher_type = "Sales Invoice" OR gl.voucher_type = "Journal Entry") AND gl.company=%(company)s 
# # # # 			{distributed_cost_center_query}
# # # # 			{order_by_statement}
# # # # 			""".format(
# # # # 				dimension_fields=dimension_fields,
# # # # 				select_fields=select_fields,
# # # # 				conditions=get_conditions(filters),
# # # # 				voucher_condition=voucher_condition,
# # # # 				distributed_cost_center_query=distributed_cost_center_query,
# # # # 				order_by_statement=order_by_statement,
# # # # 			),
# # # # 			filters,
# # # # 			as_dict=1,
# # # #     	)	
# # # #     else:
# # # #         # Handle other voucher types or raise an exception if needed
# # # #         raise frappe.ValidationError(_("Invalid voucher type specified"))

# # # #     if filters.get("presentation_currency"):
# # # #         return convert_to_presentation_currency(gl_entries, currency_map, filters.get("company"))
# # # #     else:
# # # #         return gl_entries




# # # # def get_gl_entries(filters, accounting_dimensions, voucher_filter=None):
# # # # 	currency_map = get_currency(filters)
# # # # 	select_fields = """, debit, credit, debit_in_account_currency,
# # # # 		credit_in_account_currency """

# # # # 	order_by_statement = "order by posting_date, account, creation"

# # # # 	if filters.get("include_dimensions"):
# # # # 		order_by_statement = "order by posting_date, creation"

# # # # 	voucher_condition = f"AND gl.voucher_type = '{voucher_filter}'" if voucher_filter else ""	

# # # # 	if filters.get("group_by") == "Group by Voucher":
# # # # 		order_by_statement = "order by posting_date, voucher_type, voucher_no"
# # # # 	if filters.get("group_by") == "Group by Account":
# # # # 		order_by_statement = "order by account, posting_date, creation"

# # # # 	if filters.get("include_default_book_entries"):
# # # # 		filters["company_fb"] = frappe.db.get_value(
# # # # 			"Company", filters.get("company"), "default_finance_book"
# # # # 		)

# # # # 	dimension_fields = ""
# # # # 	if accounting_dimensions:
# # # # 		dimension_fields = ", ".join(accounting_dimensions) + ","

# # # # 	distributed_cost_center_query = ""
# # # # 	if filters and filters.get("cost_center"):
# # # # 		select_fields_with_percentage = """, debit*(DCC_allocation.percentage_allocation/100) as debit,
# # # # 		credit*(DCC_allocation.percentage_allocation/100) as credit,
# # # # 		debit_in_account_currency*(DCC_allocation.percentage_allocation/100) as debit_in_account_currency,
# # # # 		credit_in_account_currency*(DCC_allocation.percentage_allocation/100) as credit_in_account_currency """

# # # # 		distributed_cost_center_query = """
# # # # 		UNION ALL
# # # # 		SELECT name as gl_entry,
# # # # 			gl.posting_date,
# # # # 			gl.account,
# # # # 			gl.party_type,
# # # # 			gl.party,
# # # # 			gl.voucher_type,
# # # # 			gl.voucher_no, {dimension_fields}
# # # # 			gl.cost_center, gl.project,
# # # # 			gl.against_voucher_type,
# # # # 			gl.against_voucher,
# # # # 			gl.account_currency,
# # # # 			gl.remarks, gl.against,
# # # # 			gl.is_opening, `tabGL Entry`.creation gl {select_fields_with_percentage}
# # # # 		FROM `tabGL Entry`,
# # # # 		(
# # # # 			SELECT parent, sum(percentage_allocation) as percentage_allocation
# # # # 			FROM `tabDistributed Cost Center`
# # # # 			WHERE cost_center IN %(cost_center)s
# # # # 			AND parent NOT IN %(cost_center)s
# # # # 			GROUP BY parent
# # # # 		) as DCC_allocation
# # # # 		WHERE company=%(company)s
# # # # 		{conditions}
# # # # 		AND posting_date <= %(to_date)s
# # # # 		AND cost_center = DCC_allocation.parent
# # # # 		""".format(
# # # # 			dimension_fields=dimension_fields,
# # # # 			select_fields_with_percentage=select_fields_with_percentage,
# # # # 			conditions=get_conditions(filters).replace("and cost_center in %(cost_center)s ", ""),
# # # # 		)
	

# # # # 	if filters.get("voucher") == "Sales Invoice":
# # # # 		gl_entries = frappe.db.sql(
# # # # 			"""
# # # # 			select
# # # # 				gl.name as gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # # # 				gl.voucher_type, gl.voucher_no, {dimension_fields}
# # # # 				gl.cost_center, gl.project,
# # # # 				gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # # # 				gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # # # 				sii.qty as item_qty, sii.item_name as item_name, sii.rate as item_rate, sii.amount as item_amount
# # # # 			from `tabGL Entry` gl
# # # # 			left join `tabSales Invoice` si on si.name = gl.voucher_no
# # # # 			left join `tabSales Invoice Item` sii on sii.parent = si.name
# # # # 			where gl.voucher_type = "Sales Invoice" AND gl.account = "1310 - Debtors - TC" AND gl.company=%(company)s 
# # # # 			{voucher_condition}
# # # # 			{distributed_cost_center_query}
# # # # 			{order_by_statement}
# # # # 			""".format(
# # # # 				dimension_fields=dimension_fields,
# # # # 				select_fields=select_fields,
# # # # 				conditions=get_conditions(filters),
# # # # 				distributed_cost_center_query=distributed_cost_center_query,
# # # # 				order_by_statement=order_by_statement,
# # # # 				voucher_condition=voucher_condition,
# # # # 			),
# # # # 			filters,
# # # # 			as_dict=1,
# # # # 		)
# # # # 	elif filters.get("voucher") == "Journal Entry":
# # # # 		gl_entries = frappe.db.sql(
# # # # 			"""
# # # # 			select
# # # # 				gl.name AS gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # # # 				gl.voucher_type, gl.voucher_no, {dimension_fields}
# # # # 				gl.cost_center, gl.project,
# # # # 				gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # # # 				gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # # # 				NULL AS item_qty, NULL AS item_name, NULL AS item_type, NULL AS item_rate, NULL AS item_amount
# # # # 			FROM `tabGL Entry` gl
# # # # 			WHERE gl.voucher_type = "Journal Entry" AND gl.company=%(company)s 
# # # # 			{distributed_cost_center_query}
# # # # 			{order_by_statement}
# # # # 			""".format(
# # # # 				dimension_fields=dimension_fields,
# # # # 				select_fields=select_fields,
# # # # 				conditions=get_conditions(filters),
# # # # 				distributed_cost_center_query=distributed_cost_center_query,
# # # # 				order_by_statement=order_by_statement,
# # # # 			),
# # # # 			filters,
# # # # 			as_dict=1,
# # # # 		)
# # # # 	else:
# # # #     # Handle other voucher types or raise an exception if needed
# # # #     raise frappe.ValidationError(_("Invalid voucher type specified"))

# # # # 	if filters.get("presentation_currency"):
# # # # 		return convert_to_presentation_currency(gl_entries, currency_map, filters.get("company"))
# # # # 	else:
# # # # 		return gl_entries


# # # def get_conditions(filters):
# # # 	conditions = []

# # # 	if filters.get("account"):
# # # 		filters.account = get_accounts_with_children(filters.account)
# # # 		conditions.append("account in %(account)s")

# # # 	if filters.get("cost_center"):
# # # 		filters.cost_center = get_cost_centers_with_children(filters.cost_center)
# # # 		conditions.append("cost_center in %(cost_center)s")

# # # 	if filters.get("voucher_no"):
# # # 		conditions.append("voucher_no=%(voucher_no)s")

# # # 	if filters.get("group_by") == "Group by Party" and not filters.get("party_type"):
# # # 		conditions.append("party_type in ('Customer', 'Supplier')")

# # # 	if filters.get("party_type"):
# # # 		conditions.append("party_type=%(party_type)s")

# # # 	if filters.get("party"):
# # # 		conditions.append("party in %(party)s")

# # # 	if not (
# # # 		filters.get("account")
# # # 		or filters.get("party")
# # # 		or filters.get("group_by") in ["Group by Account", "Group by Party"]
# # # 	):
# # # 		conditions.append("posting_date >=%(from_date)s")

# # # 	conditions.append("(posting_date <=%(to_date)s or is_opening = 'Yes')")

# # # 	if filters.get("project"):
# # # 		conditions.append("project in %(project)s")

# # # 	if filters.get("finance_book"):
# # # 		if filters.get("include_default_book_entries"):
# # # 			conditions.append(
# # # 				"(finance_book in (%(finance_book)s, %(company_fb)s, '') OR finance_book IS NULL)"
# # # 			)
# # # 		else:
# # # 			conditions.append("finance_book in (%(finance_book)s)")

# # # 	if not filters.get("show_cancelled_entries"):
# # # 		conditions.append("is_cancelled = 0")

# # # 	from frappe.desk.reportview import build_match_conditions

# # # 	match_conditions = build_match_conditions("GL Entry")

# # # 	if match_conditions:
# # # 		conditions.append(match_conditions)

# # # 	if filters.get("include_dimensions"):
# # # 		accounting_dimensions = get_accounting_dimensions(as_list=False)

# # # 		if accounting_dimensions:
# # # 			for dimension in accounting_dimensions:
# # # 				if not dimension.disabled:
# # # 					if filters.get(dimension.fieldname):
# # # 						if frappe.get_cached_value("DocType", dimension.document_type, "is_tree"):
# # # 							filters[dimension.fieldname] = get_dimension_with_children(
# # # 								dimension.document_type, filters.get(dimension.fieldname)
# # # 							)
# # # 							conditions.append("{0} in %({0})s".format(dimension.fieldname))
# # # 						else:
# # # 							conditions.append("{0} in (%({0})s)".format(dimension.fieldname))

# # # 	return "and {}".format(" and ".join(conditions)) if conditions else ""


# # # def get_accounts_with_children(accounts):
# # # 	if not isinstance(accounts, list):
# # # 		accounts = [d.strip() for d in accounts.strip().split(",") if d]

# # # 	all_accounts = []
# # # 	for d in accounts:
# # # 		if frappe.db.exists("Account", d):
# # # 			lft, rgt = frappe.db.get_value("Account", d, ["lft", "rgt"])
# # # 			children = frappe.get_all("Account", filters={"lft": [">=", lft], "rgt": ["<=", rgt]})
# # # 			all_accounts += [c.name for c in children]
# # # 		else:
# # # 			frappe.throw(_("Account: {0} does not exist").format(d))

# # # 	return list(set(all_accounts))


# # # def get_data_with_opening_closing(filters, account_details, accounting_dimensions, gl_entries):
# # # 	data = []

# # # 	gle_map = initialize_gle_map(gl_entries, filters)

# # # 	totals, entries = get_accountwise_gle(filters, accounting_dimensions, gl_entries, gle_map)

# # # 	# Opening for filtered account
# # # 	data.append(totals.opening)

# # # 	if filters.get("group_by") != "Group by Voucher (Consolidated)":
# # # 		for acc, acc_dict in iteritems(gle_map):
# # # 			# acc
# # # 			if acc_dict.entries:
# # # 				# opening
# # # 				data.append({})
# # # 				if filters.get("group_by") != "Group by Voucher":
# # # 					data.append(acc_dict.totals.opening)

# # # 				data += acc_dict.entries

# # # 				# totals
# # # 				data.append(acc_dict.totals.total)

# # # 				# closing
# # # 				if filters.get("group_by") != "Group by Voucher":
# # # 					data.append(acc_dict.totals.closing)
# # # 		data.append({})
# # # 	else:
# # # 		data += entries

# # # 	# totals
# # # 	data.append(totals.total)

# # # 	# closing
# # # 	data.append(totals.closing)

# # # 	return data


# # # def get_totals_dict():
# # # 	def _get_debit_credit_dict(label):
# # # 		return _dict(
# # # 			account="'{0}'".format(label),
# # # 			debit=0.0,
# # # 			credit=0.0,
# # # 			debit_in_account_currency=0.0,
# # # 			credit_in_account_currency=0.0,
# # # 		)

# # # 	return _dict(
# # # 		opening=_get_debit_credit_dict(TRANSLATIONS.OPENING),
# # # 		total=_get_debit_credit_dict(TRANSLATIONS.TOTAL),
# # # 		closing=_get_debit_credit_dict(TRANSLATIONS.CLOSING_TOTAL),
# # # 	)


# # # def group_by_field(group_by):
# # # 	if group_by == "Group by Party":
# # # 		return "party"
# # # 	elif group_by in ["Group by Voucher (Consolidated)", "Group by Account"]:
# # # 		return "account"
# # # 	else:
# # # 		return "voucher_no"


# # # def initialize_gle_map(gl_entries, filters):
# # # 	gle_map = OrderedDict()
# # # 	group_by = group_by_field(filters.get("group_by"))

# # # 	for gle in gl_entries:
# # # 		gle_map.setdefault(gle.get(group_by), _dict(totals=get_totals_dict(), entries=[]))
# # # 	return gle_map


# # # def get_accountwise_gle(filters, accounting_dimensions, gl_entries, gle_map):
# # # 	totals = get_totals_dict()
# # # 	entries = []
# # # 	consolidated_gle = OrderedDict()
# # # 	group_by = group_by_field(filters.get("group_by"))
# # # 	group_by_voucher_consolidated = filters.get("group_by") == "Group by Voucher (Consolidated)"

# # # 	if filters.get("show_net_values_in_party_account"):
# # # 		account_type_map = get_account_type_map(filters.get("company"))

# # # 	def update_value_in_dict(data, key, gle):
# # # 		data[key].debit += gle.debit
# # # 		data[key].credit += gle.credit

# # # 		data[key].debit_in_account_currency += gle.debit_in_account_currency
# # # 		data[key].credit_in_account_currency += gle.credit_in_account_currency

# # # 		if filters.get("show_net_values_in_party_account") and account_type_map.get(
# # # 			data[key].account
# # # 		) in ("Receivable", "Payable"):
# # # 			net_value = data[key].debit - data[key].credit
# # # 			net_value_in_account_currency = (
# # # 				data[key].debit_in_account_currency - data[key].credit_in_account_currency
# # # 			)

# # # 			if net_value < 0:
# # # 				dr_or_cr = "credit"
# # # 				rev_dr_or_cr = "debit"
# # # 			else:
# # # 				dr_or_cr = "debit"
# # # 				rev_dr_or_cr = "credit"

# # # 			data[key][dr_or_cr] = abs(net_value)
# # # 			data[key][dr_or_cr + "_in_account_currency"] = abs(net_value_in_account_currency)
# # # 			data[key][rev_dr_or_cr] = 0
# # # 			data[key][rev_dr_or_cr + "_in_account_currency"] = 0

# # # 		if data[key].against_voucher and gle.against_voucher:
# # # 			data[key].against_voucher += ", " + gle.against_voucher

# # # 	from_date, to_date = getdate(filters.from_date), getdate(filters.to_date)
# # # 	show_opening_entries = filters.get("show_opening_entries")

# # # 	for gle in gl_entries:
# # # 		group_by_value = gle.get(group_by)

# # # 		if gle.posting_date < from_date or (cstr(gle.is_opening) == "Yes" and not show_opening_entries):
# # # 			if not group_by_voucher_consolidated:
# # # 				update_value_in_dict(gle_map[group_by_value].totals, "opening", gle)
# # # 				update_value_in_dict(gle_map[group_by_value].totals, "closing", gle)

# # # 			update_value_in_dict(totals, "opening", gle)
# # # 			update_value_in_dict(totals, "closing", gle)

# # # 		elif gle.posting_date <= to_date:
# # # 			if not group_by_voucher_consolidated:
# # # 				update_value_in_dict(gle_map[group_by_value].totals, "total", gle)
# # # 				update_value_in_dict(gle_map[group_by_value].totals, "closing", gle)
# # # 				update_value_in_dict(totals, "total", gle)
# # # 				update_value_in_dict(totals, "closing", gle)

# # # 				gle_map[group_by_value].entries.append(gle)

# # # 			elif group_by_voucher_consolidated:
# # # 				keylist = [
# # # 					gle.get("voucher_type"),
# # # 					gle.get("voucher_no"),
# # # 					gle.get("account"),
# # # 					gle.get("party_type"),
# # # 					gle.get("party"),
# # # 				]
# # # 				if filters.get("include_dimensions"):
# # # 					for dim in accounting_dimensions:
# # # 						keylist.append(gle.get(dim))
# # # 					keylist.append(gle.get("cost_center"))

# # # 				key = tuple(keylist)
# # # 				if key not in consolidated_gle:
# # # 					consolidated_gle.setdefault(key, gle)
# # # 				else:
# # # 					update_value_in_dict(consolidated_gle, key, gle)

# # # 	for key, value in consolidated_gle.items():
# # # 		update_value_in_dict(totals, "total", value)
# # # 		update_value_in_dict(totals, "closing", value)
# # # 		entries.append(value)

# # # 	return totals, entries


# # # def get_account_type_map(company):
# # # 	account_type_map = frappe._dict(
# # # 		frappe.get_all(
# # # 			"Account", fields=["name", "account_type"], filters={"company": company}, as_list=1
# # # 		)
# # # 	)

# # # 	return account_type_map


# # # def get_result_as_list(data, filters):
# # # 	balance, balance_in_account_currency = 0, 0
# # # 	inv_details = get_supplier_invoice_details()

# # # 	for d in data:
# # # 		if not d.get("posting_date"):
# # # 			balance, balance_in_account_currency = 0, 0

# # # 		balance = get_balance(d, balance, "debit", "credit")
# # # 		d["balance"] = balance

# # # 		d["account_currency"] = filters.account_currency
# # # 		d["bill_no"] = inv_details.get(d.get("against_voucher"), "")

# # # 	return data


# # # def get_supplier_invoice_details():
# # # 	inv_details = {}
# # # 	for d in frappe.db.sql(
# # # 		""" select name, bill_no from `tabPurchase Invoice`
# # # 		where docstatus = 1 and bill_no is not null and bill_no != '' """,
# # # 		as_dict=1,
# # # 	):
# # # 		inv_details[d.name] = d.bill_no

# # # 	return inv_details


# # # def get_balance(row, balance, debit_field, credit_field):
# # # 	balance += row.get(debit_field, 0) - row.get(credit_field, 0)

# # # 	return balance


# # # def get_columns(filters):
# # # 	if filters.get("presentation_currency"):
# # # 		currency = filters["presentation_currency"]
# # # 	else:
# # # 		if filters.get("company"):
# # # 			currency = get_company_currency(filters["company"])
# # # 		else:
# # # 			company = get_default_company()
# # # 			currency = get_company_currency(company)

# # # 	columns = [
# # # 		{
# # # 			"label": _("GL Entry"),
# # # 			"fieldname": "gl_entry",
# # # 			"fieldtype": "Link",
# # # 			"options": "GL Entry",
# # # 			"hidden": 1,
# # # 		},
# # # 		{"label": _("Posting Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 90},
# # # 		{
# # # 			"label": _("Account"),
# # # 			"fieldname": "account",
# # # 			"fieldtype": "Link",
# # # 			"options": "Account",
# # # 			"width": 180,
# # # 		},
# # # 		{
# # # 			"label": _("Debit ({0})").format(currency),
# # # 			"fieldname": "debit",
# # # 			"fieldtype": "Float",
# # # 			"width": 100,
# # # 		},
# # # 		{
# # # 			"label": _("Credit ({0})").format(currency),
# # # 			"fieldname": "credit",
# # # 			"fieldtype": "Float",
# # # 			"width": 100,
# # # 		},
# # # 		{
# # # 			"label": _("Balance ({0})").format(currency),
# # # 			"fieldname": "balance",
# # # 			"fieldtype": "Float",
# # # 			"width": 130,
# # # 		},
# # # 	]

# # # 	columns.extend(
# # # 		[
# # # 			{"label": _("Voucher Type"), "fieldname": "voucher_type", "width": 120},
# # # 			{
# # # 				"label": _("Voucher No"),
# # # 				"fieldname": "voucher_no",
# # # 				"fieldtype": "Dynamic Link",
# # # 				"options": "voucher_type",
# # # 				"width": 180,
# # # 			},
# # # 			{
# # # 				"label": _("Item Name"),
# # # 				"fieldname": "item_name",
# # # 				"fieldtype": "Data",
# # # 				# "options": "voucher_type",
# # # 				"width": 80,
# # # 			},
# # # 			{
# # # 				"label": _("Item Type"),
# # # 				"fieldname": "item_type",
# # # 				"fieldtype": "Data",
# # # 				# "options": "voucher_type",
# # # 				"width": 80,
# # # 			},
# # # 			{
# # # 				"label": _("Item Qty"),
# # # 				"fieldname": "item_qty",
# # # 				"fieldtype": "Float",
# # # 				# "options": "voucher_type",
# # # 				"width": 80,
# # # 			},
# # # 			{
# # # 				"label": _("Item Rate"),
# # # 				"fieldname": "item_rate",
# # # 				"fieldtype": "Currency",
# # # 				# "options": "voucher_type",
# # # 				"width": 80,
# # # 			},
# # # 			{"label": _("Against Account"), "fieldname": "against", "width": 120},
# # # 			{"label": _("Party Type"), "fieldname": "party_type", "width": 100},
# # # 			{"label": _("Party"), "fieldname": "party", "width": 100},
# # # 			{"label": _("Project"), "options": "Project", "fieldname": "project", "width": 100},
# # # 		]
# # # 	)

# # # 	if filters.get("include_dimensions"):
# # # 		for dim in get_accounting_dimensions(as_list=False):
# # # 			columns.append(
# # # 				{"label": _(dim.label), "options": dim.label, "fieldname": dim.fieldname, "width": 100}
# # # 			)
# # # 		columns.append(
# # # 			{"label": _("Cost Center"), "options": "Cost Center", "fieldname": "cost_center", "width": 100}
# # # 		)

# # # 	columns.extend(
# # # 		[
# # # 			{"label": _("Against Voucher Type"), "fieldname": "against_voucher_type", "width": 100},
# # # 			{
# # # 				"label": _("Against Voucher"),
# # # 				"fieldname": "against_voucher",
# # # 				"fieldtype": "Dynamic Link",
# # # 				"options": "against_voucher_type",
# # # 				"width": 100,
# # # 			},
# # # 			{"label": _("Supplier Invoice No"), "fieldname": "bill_no", "fieldtype": "Data", "width": 100},
# # # 			{"label": _("Remarks"), "fieldname": "remarks", "width": 400},
# # # 		]
# # # 	)

# # # 	return columns


# from collections import OrderedDict

# import frappe
# from frappe import _, _dict
# from frappe.utils import cstr, getdate
# from six import iteritems

# from erpnext import get_company_currency, get_default_company
# from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import (
# 	get_accounting_dimensions,
# 	get_dimension_with_children,
# )
# from erpnext.accounts.report.financial_statements import get_cost_centers_with_children
# from erpnext.accounts.report.utils import convert_to_presentation_currency, get_currency
# from erpnext.accounts.utils import get_account_currency

# # to cache translations
# TRANSLATIONS = frappe._dict()


# def execute(filters=None):
# 	if not filters:
# 		return [], []

# 	account_details = {}

# 	if filters and filters.get("print_in_account_currency") and not filters.get("account"):
# 		frappe.throw(_("Select an account to print in account currency"))

# 	for acc in frappe.db.sql("""select name, is_group from tabAccount""", as_dict=1):
# 		account_details.setdefault(acc.name, acc)

# 	if filters.get("party"):
# 		filters.party = frappe.parse_json(filters.get("party"))

# 	validate_filters(filters, account_details)

# 	validate_party(filters)

# 	filters = set_account_currency(filters)

# 	columns = get_columns(filters)

# 	update_translations()

# 	res = get_result(filters, account_details)

# 	return columns, res


# def update_translations():
# 	TRANSLATIONS.update(
# 		dict(OPENING=_("Opening"), TOTAL=_("Total"), CLOSING_TOTAL=_("Closing (Opening + Total)"))
# 	)


# def validate_filters(filters, account_details):
# 	if not filters.get("company"):
# 		frappe.throw(_("{0} is mandatory").format(_("Company")))

# 	if not filters.get("from_date") and not filters.get("to_date"):
# 		frappe.throw(
# 			_("{0} and {1} are mandatory").format(frappe.bold(_("From Date")), frappe.bold(_("To Date")))
# 		)

# 	if filters.get("account"):
# 		filters.account = frappe.parse_json(filters.get("account"))
# 		for account in filters.account:
# 			if not account_details.get(account):
# 				frappe.throw(_("Account {0} does not exists").format(account))

# 	if filters.get("account") and filters.get("group_by") == "Group by Account":
# 		filters.account = frappe.parse_json(filters.get("account"))
# 		for account in filters.account:
# 			if account_details[account].is_group == 0:
# 				frappe.throw(_("Can not filter based on Child Account, if grouped by Account"))

# 	if filters.get("voucher_no") and filters.get("group_by") in ["Group by Voucher"]:
# 		frappe.throw(_("Can not filter based on Voucher No, if grouped by Voucher"))

# 	if filters.from_date > filters.to_date:
# 		frappe.throw(_("From Date must be before To Date"))

# 	if filters.get("project"):
# 		filters.project = frappe.parse_json(filters.get("project"))

# 	if filters.get("cost_center"):
# 		filters.cost_center = frappe.parse_json(filters.get("cost_center"))


# def validate_party(filters):
# 	party_type, party = filters.get("party_type"), filters.get("party")

# 	if party and party_type:
# 		for d in party:
# 			if not frappe.db.exists(party_type, d):
# 				frappe.throw(_("Invalid {0}: {1}").format(party_type, d))


# def set_account_currency(filters):
# 	if filters.get("account") or (filters.get("party") and len(filters.party) == 1):
# 		filters["company_currency"] = frappe.get_cached_value(
# 			"Company", filters.company, "default_currency"
# 		)
# 		account_currency = None

# 		if filters.get("account"):
# 			if len(filters.get("account")) == 1:
# 				account_currency = get_account_currency(filters.account[0])
# 			else:
# 				currency = get_account_currency(filters.account[0])
# 				is_same_account_currency = True
# 				for account in filters.get("account"):
# 					if get_account_currency(account) != currency:
# 						is_same_account_currency = False
# 						break

# 				if is_same_account_currency:
# 					account_currency = currency

# 		elif filters.get("party"):
# 			gle_currency = frappe.db.get_value(
# 				"GL Entry",
# 				{"party_type": filters.party_type, "party": filters.party[0], "company": filters.company},
# 				"account_currency",
# 			)

# 			if gle_currency:
# 				account_currency = gle_currency
# 			else:
# 				account_currency = (
# 					None
# 					if filters.party_type in ["Employee", "Student", "Shareholder", "Member"]
# 					else frappe.db.get_value(filters.party_type, filters.party[0], "default_currency")
# 				)

# 		filters["account_currency"] = account_currency or filters.company_currency
# 		if filters.account_currency != filters.company_currency and not filters.presentation_currency:
# 			filters.presentation_currency = filters.account_currency

# 	return filters


# def get_result(filters, account_details):
# 	accounting_dimensions = []
# 	if filters.get("include_dimensions"):
# 		accounting_dimensions = get_accounting_dimensions()

# 	gl_entries = get_gl_entries(filters, accounting_dimensions)

# 	data = get_data_with_opening_closing(filters, account_details, accounting_dimensions, gl_entries)

# 	result = get_result_as_list(data, filters)

# 	return result


# def get_gl_entries(filters, accounting_dimensions):
# 	currency_map = get_currency(filters)
# 	select_fields = """, debit, credit, debit_in_account_currency,
# 		credit_in_account_currency """

# 	order_by_statement = "order by posting_date, account, creation"

# 	if filters.get("include_dimensions"):
# 		order_by_statement = "order by posting_date, creation"

# 	if filters.get("group_by") == "Group by Voucher":
# 		order_by_statement = "order by posting_date, voucher_type, voucher_no"
# 	if filters.get("group_by") == "Group by Account":
# 		order_by_statement = "order by account, posting_date, creation"

# 	if filters.get("include_default_book_entries"):
# 		filters["company_fb"] = frappe.db.get_value(
# 			"Company", filters.get("company"), "default_finance_book"
# 		)

# 	dimension_fields = ""
# 	if accounting_dimensions:
# 		dimension_fields = ", ".join(accounting_dimensions) + ","

# 	distributed_cost_center_query = ""
# 	if filters and filters.get("cost_center"):
# 		select_fields_with_percentage = """, debit*(DCC_allocation.percentage_allocation/100) as debit,
# 		credit*(DCC_allocation.percentage_allocation/100) as credit,
# 		debit_in_account_currency*(DCC_allocation.percentage_allocation/100) as debit_in_account_currency,
# 		credit_in_account_currency*(DCC_allocation.percentage_allocation/100) as credit_in_account_currency """

# 		distributed_cost_center_query = """
# 		UNION ALL
# 		SELECT name as gl_entry,
# 			posting_date,
# 			account,
# 			party_type,
# 			party,
# 			voucher_type,
# 			voucher_no, {dimension_fields}
# 			cost_center, project,
# 			against_voucher_type,
# 			against_voucher,
# 			account_currency,
# 			remarks, against,
# 			is_opening, `tabGL Entry`.creation {select_fields_with_percentage}
# 		FROM `tabGL Entry`,
# 		(
# 			SELECT parent, sum(percentage_allocation) as percentage_allocation
# 			FROM `tabDistributed Cost Center`
# 			WHERE cost_center IN %(cost_center)s
# 			AND parent NOT IN %(cost_center)s
# 			GROUP BY parent
# 		) as DCC_allocation
# 		WHERE company=%(company)s
# 		{conditions}
# 		AND posting_date <= %(to_date)s
# 		AND cost_center = DCC_allocation.parent
# 		""".format(
# 			dimension_fields=dimension_fields,
# 			select_fields_with_percentage=select_fields_with_percentage,
# 			conditions=get_conditions(filters).replace("and cost_center in %(cost_center)s ", ""),
# 		)

# 	gl_entries = frappe.db.sql(
# 		"""
# 		select
# 			gl.name as gl_entry, gl.posting_date as posting_date, gl.account, gl.party_type, gl.party,
# 			gl.voucher_type, gl.voucher_no, {dimension_fields}
# 			gl.cost_center, gl.project,
# 			gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# 			gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# 			si.name as sales_invoice_name,
# 			sii.qty as item_qty,
# 			sii.item_qty as qty_in_cylinder,
# 			sii.qty / 1000 as item_qty_in_ton,
# 			sii.item_name as item_name,
# 			sii.rate as item_rate,
# 			sii.amount as item_amount,
# 			sii.item_type as item_type,
# 			je.cheque_no as journal_entry_cheque_no,
# 			je.cheque_date as journal_entry_cheque_date,
# 			pr.bank as payment_receipt_bank
# 		from `tabGL Entry` gl
# 		LEFT JOIN
# 			`tabSales Invoice` si ON gl.voucher_no = si.name AND gl.voucher_type = 'Sales Invoice'
# 		LEFT JOIN
# 			`tabSales Invoice Item` sii ON sii.parent = si.name
# 		LEFT JOIN
# 			`tabJournal Entry` je ON gl.voucher_no = je.name AND gl.voucher_type = 'Journal Entry'	
# 		LEFT JOIN
# 			`tabPayments and Receipts` pr ON je.payments_and_receipts = pr.name
# 		WHERE
# 			(gl.voucher_type = 'Sales Invoice' OR gl.voucher_type = 'Journal Entry') AND gl.account = 'Debtors - SL'
# 			AND gl.company=%(company)s {conditions}
		
# 		{distributed_cost_center_query}
# 		{order_by_statement}
# 		""".format(
# 			dimension_fields=dimension_fields,
# 			select_fields=select_fields,
# 			conditions=new_conditions(filters),
# 			distributed_cost_center_query=distributed_cost_center_query,
# 			order_by_statement=order_by_statement,
			
# 		),
# 		filters,
# 		as_dict=1,
# 	)

# 	if filters.get("presentation_currency"):
# 		return convert_to_presentation_currency(gl_entries, currency_map, filters.get("company"))
# 	else:
# 		return gl_entries


# def get_conditions(filters):
# 	conditions = []

# 	if filters.get("account"):
# 		filters.account = get_accounts_with_children(filters.account)
# 		conditions.append("account in %(account)s")

# 	if filters.get("cost_center"):
# 		filters.cost_center = get_cost_centers_with_children(filters.cost_center)
# 		conditions.append("cost_center in %(cost_center)s")

# 	if filters.get("voucher_no"):
# 		conditions.append("voucher_no=%(voucher_no)s")

# 	if filters.get("group_by") == "Group by Party" and not filters.get("party_type"):
# 		conditions.append("party_type in ('Customer', 'Supplier')")

# 	if filters.get("party_type"):
# 		conditions.append("party_type=%(party_type)s")

# 	if filters.get("party"):
# 		conditions.append("party in %(party)s")

# 	if not (
# 		filters.get("account")
# 		or filters.get("party")
# 		or filters.get("group_by") in ["Group by Account", "Group by Party"]
# 	):
# 		conditions.append("posting_date >=%(from_date)s")

# 	conditions.append("(posting_date <=%(to_date)s or is_opening = 'Yes')")

# 	if filters.get("project"):
# 		conditions.append("project in %(project)s")

# 	if filters.get("finance_book"):
# 		if filters.get("include_default_book_entries"):
# 			conditions.append(
# 				"(finance_book in (%(finance_book)s, %(company_fb)s, '') OR finance_book IS NULL)"
# 			)
# 		else:
# 			conditions.append("finance_book in (%(finance_book)s)")

# 	if not filters.get("show_cancelled_entries"):
# 		conditions.append("is_cancelled = 0")

# 	from frappe.desk.reportview import build_match_conditions

# 	match_conditions = build_match_conditions("GL Entry")

# 	if match_conditions:
# 		conditions.append(match_conditions)

# 	if filters.get("include_dimensions"):
# 		accounting_dimensions = get_accounting_dimensions(as_list=False)

# 		if accounting_dimensions:
# 			for dimension in accounting_dimensions:
# 				if not dimension.disabled:
# 					if filters.get(dimension.fieldname):
# 						if frappe.get_cached_value("DocType", dimension.document_type, "is_tree"):
# 							filters[dimension.fieldname] = get_dimension_with_children(
# 								dimension.document_type, filters.get(dimension.fieldname)
# 							)
# 							conditions.append("{0} in %({0})s".format(dimension.fieldname))
# 						else:
# 							conditions.append("{0} in (%({0})s)".format(dimension.fieldname))

# 	return "and {}".format(" and ".join(conditions)) if conditions else ""

# def new_conditions(filters):
# 	conditions = []

# 	if filters.get("account"):
# 		filters.account = get_accounts_with_children(filters.account)
# 		conditions.append("gl.account in %(account)s")

# 	if filters.get("cost_center"):
# 		filters.cost_center = get_cost_centers_with_children(filters.cost_center)
# 		conditions.append("gl.cost_center in %(cost_center)s")

# 	if filters.get("voucher_no"):
# 		conditions.append("gl.voucher_no=%(voucher_no)s")

# 	if filters.get("group_by") == "Group by Party" and not filters.get("party_type"):
# 		conditions.append("gl.party_type in ('Customer', 'Supplier')")

# 	if filters.get("party_type"):
# 		conditions.append("gl.party_type=%(party_type)s")

# 	if filters.get("party"):
# 		conditions.append("gl.party in %(party)s")

# 	if not (
# 		filters.get("account")
# 		or filters.get("party")
# 		or filters.get("group_by") in ["Group by Account", "Group by Party"]
# 	):
# 		conditions.append("gl.posting_date >=%(from_date)s")

# 	conditions.append("(gl.posting_date <=%(to_date)s or gl.is_opening = 'Yes')")

# 	if filters.get("project"):
# 		conditions.append("gl.project in %(project)s")

# 	if filters.get("finance_book"):
# 		if filters.get("include_default_book_entries"):
# 			conditions.append(
# 				"(gl.finance_book in (%(finance_book)s, %(company_fb)s, '') OR finance_book IS NULL)"
# 			)
# 		else:
# 			conditions.append("gl.finance_book in (%(finance_book)s)")

# 	if not filters.get("show_cancelled_entries"):
# 		conditions.append("gl.is_cancelled = 0")

# 	from frappe.desk.reportview import build_match_conditions

# 	match_conditions = build_match_conditions("GL Entry")

# 	if match_conditions:
# 		conditions.append(match_conditions)

# 	if filters.get("include_dimensions"):
# 		accounting_dimensions = get_accounting_dimensions(as_list=False)

# 		if accounting_dimensions:
# 			for dimension in accounting_dimensions:
# 				if not dimension.disabled:
# 					if filters.get(dimension.fieldname):
# 						if frappe.get_cached_value("DocType", dimension.document_type, "is_tree"):
# 							filters[dimension.fieldname] = get_dimension_with_children(
# 								dimension.document_type, filters.get(dimension.fieldname)
# 							)
# 							conditions.append("{0} in %({0})s".format(dimension.fieldname))
# 						else:
# 							conditions.append("{0} in (%({0})s)".format(dimension.fieldname))

# 	return "and {}".format(" and ".join(conditions)) if conditions else ""

# def get_accounts_with_children(accounts):
# 	if not isinstance(accounts, list):
# 		accounts = [d.strip() for d in accounts.strip().split(",") if d]

# 	all_accounts = []
# 	for d in accounts:
# 		if frappe.db.exists("Account", d):
# 			lft, rgt = frappe.db.get_value("Account", d, ["lft", "rgt"])
# 			children = frappe.get_all("Account", filters={"lft": [">=", lft], "rgt": ["<=", rgt]})
# 			all_accounts += [c.name for c in children]
# 		else:
# 			frappe.throw(_("Account: {0} does not exist").format(d))

# 	return list(set(all_accounts))


# def get_data_with_opening_closing(filters, account_details, accounting_dimensions, gl_entries):
# 	data = []

# 	gle_map = initialize_gle_map(gl_entries, filters)

# 	totals, entries = get_accountwise_gle(filters, accounting_dimensions, gl_entries, gle_map)

# 	# Opening for filtered account
# 	data.append(totals.opening)

# 	if filters.get("group_by") != "Group by Voucher (Consolidated)":
# 		for acc, acc_dict in iteritems(gle_map):
# 			# acc
# 			if acc_dict.entries:
# 				# opening
# 				data.append({})
# 				if filters.get("group_by") != "Group by Voucher":
# 					data.append(acc_dict.totals.opening)

# 				data += acc_dict.entries

# 				# totals
# 				data.append(acc_dict.totals.total)

# 				# closing
# 				if filters.get("group_by") != "Group by Voucher":
# 					data.append(acc_dict.totals.closing)
# 		data.append({})
# 	else:
# 		data += entries

# 	# totals
# 	data.append(totals.total)

# 	# closing
# 	data.append(totals.closing)

# 	return data


# def get_totals_dict():
# 	def _get_debit_credit_dict(label):
# 		return _dict(
# 			account="'{0}'".format(label),
# 			debit=0.0,
# 			credit=0.0,
# 			debit_in_account_currency=0.0,
# 			credit_in_account_currency=0.0,
# 		)

# 	return _dict(
# 		opening=_get_debit_credit_dict(TRANSLATIONS.OPENING),
# 		total=_get_debit_credit_dict(TRANSLATIONS.TOTAL),
# 		closing=_get_debit_credit_dict(TRANSLATIONS.CLOSING_TOTAL),
# 	)


# def group_by_field(group_by):
# 	if group_by == "Group by Party":
# 		return "party"
# 	elif group_by in ["Group by Voucher (Consolidated)", "Group by Account"]:
# 		return "account"
# 	else:
# 		return "voucher_no"


# def initialize_gle_map(gl_entries, filters):
# 	gle_map = OrderedDict()
# 	group_by = group_by_field(filters.get("group_by"))

# 	for gle in gl_entries:
# 		gle_map.setdefault(gle.get(group_by), _dict(totals=get_totals_dict(), entries=[]))
# 	return gle_map


# def get_accountwise_gle(filters, accounting_dimensions, gl_entries, gle_map):
# 	totals = get_totals_dict()
# 	entries = []
# 	consolidated_gle = OrderedDict()
# 	group_by = group_by_field(filters.get("group_by"))
# 	group_by_voucher_consolidated = filters.get("group_by") == "Group by Voucher (Consolidated)"

# 	if filters.get("show_net_values_in_party_account"):
# 		account_type_map = get_account_type_map(filters.get("company"))

# 	def update_value_in_dict(data, key, gle):
# 		data[key].debit += gle.debit
# 		data[key].credit += gle.credit

# 		data[key].debit_in_account_currency += gle.debit_in_account_currency
# 		data[key].credit_in_account_currency += gle.credit_in_account_currency

# 		if filters.get("show_net_values_in_party_account") and account_type_map.get(
# 			data[key].account
# 		) in ("Receivable", "Payable"):
# 			net_value = data[key].debit - data[key].credit
# 			net_value_in_account_currency = (
# 				data[key].debit_in_account_currency - data[key].credit_in_account_currency
# 			)

# 			if net_value < 0:
# 				dr_or_cr = "credit"
# 				rev_dr_or_cr = "debit"
# 			else:
# 				dr_or_cr = "debit"
# 				rev_dr_or_cr = "credit"

# 			data[key][dr_or_cr] = abs(net_value)
# 			data[key][dr_or_cr + "_in_account_currency"] = abs(net_value_in_account_currency)
# 			data[key][rev_dr_or_cr] = 0
# 			data[key][rev_dr_or_cr + "_in_account_currency"] = 0

# 		if data[key].against_voucher and gle.against_voucher:
# 			data[key].against_voucher += ", " + gle.against_voucher

# 	from_date, to_date = getdate(filters.from_date), getdate(filters.to_date)
# 	show_opening_entries = filters.get("show_opening_entries")

# 	for gle in gl_entries:
# 		group_by_value = gle.get(group_by)

# 		if gle.posting_date < from_date or (cstr(gle.is_opening) == "Yes" and not show_opening_entries):
# 			if not group_by_voucher_consolidated:
# 				update_value_in_dict(gle_map[group_by_value].totals, "opening", gle)
# 				update_value_in_dict(gle_map[group_by_value].totals, "closing", gle)

# 			update_value_in_dict(totals, "opening", gle)
# 			update_value_in_dict(totals, "closing", gle)

# 		elif gle.posting_date <= to_date:
# 			if not group_by_voucher_consolidated:
# 				update_value_in_dict(gle_map[group_by_value].totals, "total", gle)
# 				update_value_in_dict(gle_map[group_by_value].totals, "closing", gle)
# 				update_value_in_dict(totals, "total", gle)
# 				update_value_in_dict(totals, "closing", gle)

# 				gle_map[group_by_value].entries.append(gle)

# 			elif group_by_voucher_consolidated:
# 				keylist = [
# 					gle.get("voucher_type"),
# 					gle.get("voucher_no"),
# 					gle.get("account"),
# 					gle.get("party_type"),
# 					gle.get("party"),
# 				]
# 				if filters.get("include_dimensions"):
# 					for dim in accounting_dimensions:
# 						keylist.append(gle.get(dim))
# 					keylist.append(gle.get("cost_center"))

# 				key = tuple(keylist)
# 				if key not in consolidated_gle:
# 					consolidated_gle.setdefault(key, gle)
# 				else:
# 					update_value_in_dict(consolidated_gle, key, gle)

# 	for key, value in consolidated_gle.items():
# 		update_value_in_dict(totals, "total", value)
# 		update_value_in_dict(totals, "closing", value)
# 		entries.append(value)

# 	return totals, entries


# def get_account_type_map(company):
# 	account_type_map = frappe._dict(
# 		frappe.get_all(
# 			"Account", fields=["name", "account_type"], filters={"company": company}, as_list=1
# 		)
# 	)

# 	return account_type_map


# def get_result_as_list(data, filters):
# 	balance, balance_in_account_currency = 0, 0
# 	inv_details = get_supplier_invoice_details()

# 	for d in data:
# 		if not d.get("posting_date"):
# 			balance, balance_in_account_currency = 0, 0

# 		balance = get_balance(d, balance, "debit", "credit")
# 		d["balance"] = balance

# 		d["account_currency"] = filters.account_currency
# 		d["bill_no"] = inv_details.get(d.get("against_voucher"), "")

# 	return data


# def get_supplier_invoice_details():
# 	inv_details = {}
# 	for d in frappe.db.sql(
# 		""" select name, bill_no from `tabPurchase Invoice`
# 		where docstatus = 1 and bill_no is not null and bill_no != '' """,
# 		as_dict=1,
# 	):
# 		inv_details[d.name] = d.bill_no

# 	return inv_details


# def get_balance(row, balance, debit_field, credit_field):
# 	balance += row.get(debit_field, 0) - row.get(credit_field, 0)

# 	return balance


# def get_columns(filters):
# 	if filters.get("presentation_currency"):
# 		currency = filters["presentation_currency"]
# 	else:
# 		if filters.get("company"):
# 			currency = get_company_currency(filters["company"])
# 		else:
# 			company = get_default_company()
# 			currency = get_company_currency(company)

# 	columns = [
# 		{
# 			"label": _("GL Entry"),
# 			"fieldname": "gl_entry",
# 			"fieldtype": "Link",
# 			"options": "GL Entry",
# 			"hidden": 1,
# 		},
# 		{"label": _("Posting Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 90},
# 		{
# 			"label": _("Account"),
# 			"fieldname": "account",
# 			"fieldtype": "Link",
# 			"options": "Account",
# 			"width": 180,
# 		},
# 		{
# 			"label": _("Debit ({0})").format(currency),
# 			"fieldname": "debit",
# 			"fieldtype": "Float",
# 			"width": 100,
# 		},
# 		{
# 			"label": _("Credit ({0})").format(currency),
# 			"fieldname": "credit",
# 			"fieldtype": "Float",
# 			"width": 100,
# 		},
# 		{
# 			"label": _("Balance ({0})").format(currency),
# 			"fieldname": "balance",
# 			"fieldtype": "Float",
# 			"width": 130,
# 		},
# 	]

# 	columns.extend(
# 		[
# 			{"label": _("Voucher Type"), "fieldname": "voucher_type", "width": 120},
# 			{
# 				"label": _("Voucher No"),
# 				"fieldname": "voucher_no",
# 				"fieldtype": "Dynamic Link",
# 				"options": "voucher_type",
# 				"width": 180,
# 			},
# 			{
# 				"label": _("Item Name"),
# 				"fieldname": "item_name",
# 				"fieldtype": "Data",
# 				# "options": "voucher_type",
# 				"width": 80,
# 			},
# 			{
# 				"label": _("Item Type"),
# 				"fieldname": "item_type",
# 				"fieldtype": "Data",
# 				# "options": "voucher_type",
# 				"width": 80,
# 			},
# 			{
# 				"label": _("Qty In KG"),
# 				"fieldname": "item_qty",
# 				"fieldtype": "Float",
# 				# "options": "voucher_type",
# 				"width": 80,
# 			},
# 			{
# 				"label": _("Qty In Cylinder"),
# 				"fieldname": "qty_in_cylinder",
# 				"fieldtype": "Float",
# 				# "options": "voucher_type",
# 				"width": 80,
# 			},
# 			{
# 				"label": _("Qty In Ton"),
# 				"fieldname": "item_qty_in_ton",
# 				"fieldtype": "Float",
# 				# "options": "voucher_type",
# 				"width": 80,
# 			},
# 			{
# 				"label": _("Item Rate"),
# 				"fieldname": "item_rate",
# 				"fieldtype": "Currency",
# 				# "options": "voucher_type",
# 				"width": 80,
# 			},
# 			{
# 				"label": _("Bank"),
# 				"fieldname": "payment_receipt_bank",
# 				"fieldtype": "Link",
# 				"options": "Bank",
# 				"width": 80,
# 			},
# 			{
# 				"label": _("Cheque No"),
# 				"fieldname": "journal_entry_cheque_no",
# 				"fieldtype": "Data",
# 				# "options": "voucher_type",
# 				"width": 80,
# 			},
# 			{
# 				"label": _("Cheque Date"),
# 				"fieldname": "journal_entry_cheque_date",
# 				"fieldtype": "Date",
# 				# "options": "voucher_type",
# 				"width": 80,
# 			},
# 			{"label": _("Against Account"), "fieldname": "against", "width": 120},
# 			{"label": _("Party Type"), "fieldname": "party_type", "width": 100},
# 			{"label": _("Party"), "fieldname": "party", "width": 100},
# 			{"label": _("Project"), "options": "Project", "fieldname": "project", "width": 100},
# 		]
# 	)

# 	if filters.get("include_dimensions"):
# 		for dim in get_accounting_dimensions(as_list=False):
# 			columns.append(
# 				{"label": _(dim.label), "options": dim.label, "fieldname": dim.fieldname, "width": 100}
# 			)
# 		columns.append(
# 			{"label": _("Cost Center"), "options": "Cost Center", "fieldname": "cost_center", "width": 100}
# 		)

# 	columns.extend(
# 		[
# 			{"label": _("Against Voucher Type"), "fieldname": "against_voucher_type", "width": 100},
# 			{
# 				"label": _("Against Voucher"),
# 				"fieldname": "against_voucher",
# 				"fieldtype": "Dynamic Link",
# 				"options": "against_voucher_type",
# 				"width": 100,
# 			},
# 			{"label": _("Supplier Invoice No"), "fieldname": "bill_no", "fieldtype": "Data", "width": 100},
# 			{"label": _("Remarks"), "fieldname": "remarks", "width": 400},
# 		]
# 	)

# 	return columns




# # # import frappe


# # # Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
# # # License: GNU General Public License v3. See license.txt


# # from collections import OrderedDict

# # import frappe
# # from frappe import _, _dict
# # from frappe.utils import cstr, getdate
# # from six import iteritems

# # from erpnext import get_company_currency, get_default_company
# # from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import (
# # 	get_accounting_dimensions,
# # 	get_dimension_with_children,
# # )
# # from erpnext.accounts.report.financial_statements import get_cost_centers_with_children
# # from erpnext.accounts.report.utils import convert_to_presentation_currency, get_currency
# # from erpnext.accounts.utils import get_account_currency

# # # to cache translations
# # TRANSLATIONS = frappe._dict()


# # def execute(filters=None):
# # 	if not filters:
# # 		return [], []

# # 	account_details = {}

# # 	if filters and filters.get("print_in_account_currency") and not filters.get("account"):
# # 		frappe.throw(_("Select an account to print in account currency"))

# # 	for acc in frappe.db.sql("""select name, is_group from tabAccount""", as_dict=1):
# # 		account_details.setdefault(acc.name, acc)

# # 	if filters.get("party"):
# # 		filters.party = frappe.parse_json(filters.get("party"))

# # 	validate_filters(filters, account_details)

# # 	validate_party(filters)

# # 	filters = set_account_currency(filters)

# # 	columns = get_columns(filters)

# # 	update_translations()

# # 	res = get_result(filters, account_details)

# # 	return columns, res


# # def update_translations():
# # 	TRANSLATIONS.update(
# # 		dict(OPENING=_("Opening"), TOTAL=_("Total"), CLOSING_TOTAL=_("Closing (Opening + Total)"))
# # 	)


# # def validate_filters(filters, account_details):
# # 	if not filters.get("company"):
# # 		frappe.throw(_("{0} is mandatory").format(_("Company")))

# # 	if not filters.get("from_date") and not filters.get("to_date"):
# # 		frappe.throw(
# # 			_("{0} and {1} are mandatory").format(frappe.bold(_("From Date")), frappe.bold(_("To Date")))
# # 		)

# # 	if filters.get("account"):
# # 		filters.account = frappe.parse_json(filters.get("account"))
# # 		for account in filters.account:
# # 			if not account_details.get(account):
# # 				frappe.throw(_("Account {0} does not exists").format(account))

# # 	if filters.get("account") and filters.get("group_by") == "Group by Account":
# # 		filters.account = frappe.parse_json(filters.get("account"))
# # 		for account in filters.account:
# # 			if account_details[account].is_group == 0:
# # 				frappe.throw(_("Can not filter based on Child Account, if grouped by Account"))

# # 	if filters.get("voucher_no") and filters.get("group_by") in ["Group by Voucher"]:
# # 		frappe.throw(_("Can not filter based on Voucher No, if grouped by Voucher"))

# # 	if filters.from_date > filters.to_date:
# # 		frappe.throw(_("From Date must be before To Date"))

# # 	if filters.get("project"):
# # 		filters.project = frappe.parse_json(filters.get("project"))

# # 	if filters.get("cost_center"):
# # 		filters.cost_center = frappe.parse_json(filters.get("cost_center"))


# # def validate_party(filters):
# # 	party_type, party = filters.get("party_type"), filters.get("party")

# # 	if party and party_type:
# # 		for d in party:
# # 			if not frappe.db.exists(party_type, d):
# # 				frappe.throw(_("Invalid {0}: {1}").format(party_type, d))


# # def set_account_currency(filters):
# # 	if filters.get("account") or (filters.get("party") and len(filters.party) == 1):
# # 		filters["company_currency"] = frappe.get_cached_value(
# # 			"Company", filters.company, "default_currency"
# # 		)
# # 		account_currency = None

# # 		if filters.get("account"):
# # 			if len(filters.get("account")) == 1:
# # 				account_currency = get_account_currency(filters.account[0])
# # 			else:
# # 				currency = get_account_currency(filters.account[0])
# # 				is_same_account_currency = True
# # 				for account in filters.get("account"):
# # 					if get_account_currency(account) != currency:
# # 						is_same_account_currency = False
# # 						break

# # 				if is_same_account_currency:
# # 					account_currency = currency

# # 		elif filters.get("party"):
# # 			gle_currency = frappe.db.get_value(
# # 				"GL Entry",
# # 				{"party_type": filters.party_type, "party": filters.party[0], "company": filters.company},
# # 				"account_currency",
# # 			)

# # 			if gle_currency:
# # 				account_currency = gle_currency
# # 			else:
# # 				account_currency = (
# # 					None
# # 					if filters.party_type in ["Employee", "Student", "Shareholder", "Member"]
# # 					else frappe.db.get_value(filters.party_type, filters.party[0], "default_currency")
# # 				)

# # 		filters["account_currency"] = account_currency or filters.company_currency
# # 		if filters.account_currency != filters.company_currency and not filters.presentation_currency:
# # 			filters.presentation_currency = filters.account_currency

# # 	return filters


# # def get_result(filters, account_details):
# # 	accounting_dimensions = []
# # 	if filters.get("include_dimensions"):
# # 		accounting_dimensions = get_accounting_dimensions()

# # 	gl_entries = get_gl_entries(filters, accounting_dimensions, filters.get("voucher"))

# # 	data = get_data_with_opening_closing(filters, account_details, accounting_dimensions, gl_entries)

# # 	result = get_result_as_list(data, filters)

# # 	return result







# # def get_gl_entries(filters, accounting_dimensions, voucher_filter=None):
# #     currency_map = get_currency(filters)
# #     select_fields = """, debit, credit, debit_in_account_currency,
# #         credit_in_account_currency """

# #     order_by_statement = "order by posting_date, account, creation"

# #     if filters.get("include_dimensions"):
# #         order_by_statement = "order by posting_date, creation"

# #     voucher_condition = f"AND gl.voucher_type = '{voucher_filter}'" if voucher_filter else ""

# #     if filters.get("group_by") == "Group by Voucher":
# #         order_by_statement = "order by posting_date, voucher_type, voucher_no"
# #     if filters.get("group_by") == "Group by Account":
# #         order_by_statement = "order by account, posting_date, creation"

# #     if filters.get("include_default_book_entries"):
# #         filters["company_fb"] = frappe.db.get_value(
# #             "Company", filters.get("company"), "default_finance_book"
# #         )

# #     dimension_fields = ""
# #     if accounting_dimensions:
# #         dimension_fields = ", ".join(accounting_dimensions) + ","

# #     distributed_cost_center_query = ""
# #     if filters and filters.get("cost_center"):
# #         select_fields_with_percentage = """, debit*(DCC_allocation.percentage_allocation/100) as debit,
# #         credit*(DCC_allocation.percentage_allocation/100) as credit,
# #         debit_in_account_currency*(DCC_allocation.percentage_allocation/100) as debit_in_account_currency,
# #         credit_in_account_currency*(DCC_allocation.percentage_allocation/100) as credit_in_account_currency """

# #         distributed_cost_center_query = """
# #         UNION ALL
# #         SELECT name as gl_entry,
# #             gl.posting_date,
# #             gl.account,
# #             gl.party_type,
# #             gl.party,
# #             gl.voucher_type,
# #             gl.voucher_no, {dimension_fields}
# #             gl.cost_center, gl.project,
# #             gl.against_voucher_type,
# #             gl.against_voucher,
# #             gl.account_currency,
# #             gl.remarks, gl.against,
# #             gl.is_opening, `tabGL Entry`.creation gl {select_fields_with_percentage}
# #         FROM `tabGL Entry`,
# #         (
# #             SELECT parent, sum(percentage_allocation) as percentage_allocation
# #             FROM `tabDistributed Cost Center`
# #             WHERE cost_center IN %(cost_center)s
# #             AND parent NOT IN %(cost_center)s
# #             GROUP BY parent
# #         ) as DCC_allocation
# #         WHERE company=%(company)s
# #         {conditions}
# #         AND posting_date <= %(to_date)s
# #         AND cost_center = DCC_allocation.parent
# #         """.format(
# #             dimension_fields=dimension_fields,
# #             select_fields_with_percentage=select_fields_with_percentage,
# #             conditions=get_conditions(filters).replace("and cost_center in %(cost_center)s ", ""),
# #         )


# #     if filters.get("voucher") == "All":
# #         gl_entries = frappe.db.sql(
# #             """
# #             select
# #                 gl.name as gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# #                 gl.voucher_type, gl.voucher_no, {dimension_fields}
# #                 gl.cost_center, gl.project,
# #                 gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# #                 gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# #                 si.name as sales_invoice_name,
# #     			sii.qty as item_qty,
# #     			sii.item_name as item_name,
# #     			sii.rate as item_rate,
# #     			sii.amount as item_amount,
# # 				sii.item_type as item_type
# #             from `tabGL Entry` gl
# #             LEFT JOIN
# #     			`tabSales Invoice` si ON gl.voucher_no = si.name AND gl.voucher_type = 'Sales Invoice' AND gl.account = 'Debtors - SL'
# # 			LEFT JOIN
# #     			`tabSales Invoice Item` sii ON sii.parent = si.name
# # 			WHERE
# #     			(gl.voucher_type = 'Sales Invoice' AND gl.account = 'Debtors - SL')
# #     			OR
# #     			(gl.voucher_type = 'Journal Entry' AND gl.account = 'Debtors - SL') AND gl.company=%(company)s
            
# #             {distributed_cost_center_query}
# #             {order_by_statement}
# #             """.format(
# #                 dimension_fields=dimension_fields,
# #                 select_fields=select_fields,
# #                 conditions=get_conditions(filters),
# #                 distributed_cost_center_query=distributed_cost_center_query,
# #                 order_by_statement=order_by_statement,
# #                 voucher_condition=voucher_condition,
# #             ),
# #             filters,
# #             as_dict=1,
# #         )
# #     elif filters.get("voucher") == "Journal Entry":
# #         gl_entries = frappe.db.sql(
# #             """
# #             select
# #                 gl.name AS gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# #                 gl.voucher_type, gl.voucher_no, {dimension_fields}
# #                 gl.cost_center, gl.project,
# #                 gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# #                 gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields}	
# #             FROM `tabGL Entry` gl
# #             WHERE gl.voucher_type = "Journal Entry" AND gl.account = "Debtors - SL" AND gl.company=%(company)s 
# #             {distributed_cost_center_query}
# #             {order_by_statement}
# #             """.format(
# #                 dimension_fields=dimension_fields,
# #                 select_fields=select_fields,
# #                 conditions=get_conditions(filters),
# #                 distributed_cost_center_query=distributed_cost_center_query,
# #                 order_by_statement=order_by_statement,
# #             ),
# #             filters,
# #             as_dict=1,
# #         )
# #     elif filters.get("voucher") == "Sales Invoice":
# #         gl_entries = frappe.db.sql(
# #             """
# #             select
# #                 gl.name as gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# #                 gl.voucher_type, gl.voucher_no, {dimension_fields}
# #                 gl.cost_center, gl.project,
# #                 gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# #                 gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# #                 sii.qty as item_qty, sii.item_type as item_type, sii.item_name as item_name, sii.rate as item_rate, sii.amount as item_amount
# #             from `tabGL Entry` gl
# #             left join `tabSales Invoice` si on si.name = gl.voucher_no
# #             left join `tabSales Invoice Item` sii on sii.parent = si.name
# #             where gl.voucher_type = "Sales Invoice" AND gl.account = "Debtors - SL" AND gl.company=%(company)s
# #             {voucher_condition}
# #             {distributed_cost_center_query}
# #             {order_by_statement}
# #             """.format(
# #                 dimension_fields=dimension_fields,
# #                 select_fields=select_fields,
# #                 conditions=get_conditions(filters),
# #                 distributed_cost_center_query=distributed_cost_center_query,
# #                 order_by_statement=order_by_statement,
# #                 voucher_condition=voucher_condition,
# #             ),
# #             filters,
# #             as_dict=1,
# #         )	
# #     else:
# #         # Handle other voucher types or raise an exception if needed
# #         raise frappe.ValidationError(_("Invalid voucher type specified"))

# #     if filters.get("presentation_currency"):
# #         return convert_to_presentation_currency(gl_entries, currency_map, filters.get("company"))
# #     else:
# #         return gl_entries




# # # def get_gl_entries(filters, accounting_dimensions, voucher_filter=None):
# # #     currency_map = get_currency(filters)
# # #     select_fields = """, debit, credit, debit_in_account_currency,
# # #         credit_in_account_currency """

# # #     order_by_statement = "order by posting_date, account, creation"

# # #     if filters.get("include_dimensions"):
# # #         order_by_statement = "order by posting_date, creation"

# # #     voucher_condition = f"AND gl.voucher_type = '{voucher_filter}'" if voucher_filter else ""

# # #     if filters.get("group_by") == "Group by Voucher":
# # #         order_by_statement = "order by posting_date, voucher_type, voucher_no"
# # #     if filters.get("group_by") == "Group by Account":
# # #         order_by_statement = "order by account, posting_date, creation"

# # #     if filters.get("include_default_book_entries"):
# # #         filters["company_fb"] = frappe.db.get_value(
# # #             "Company", filters.get("company"), "default_finance_book"
# # #         )

# # #     dimension_fields = ""
# # #     if accounting_dimensions:
# # #         dimension_fields = ", ".join(accounting_dimensions) + ","

# # #     distributed_cost_center_query = ""
# # #     if filters and filters.get("cost_center"):
# # #         select_fields_with_percentage = """, debit*(DCC_allocation.percentage_allocation/100) as debit,
# # #         credit*(DCC_allocation.percentage_allocation/100) as credit,
# # #         debit_in_account_currency*(DCC_allocation.percentage_allocation/100) as debit_in_account_currency,
# # #         credit_in_account_currency*(DCC_allocation.percentage_allocation/100) as credit_in_account_currency """

# # #         distributed_cost_center_query = """
# # #         UNION ALL
# # #         SELECT name as gl_entry,
# # #             gl.posting_date,
# # #             gl.account,
# # #             gl.party_type,
# # #             gl.party,
# # #             gl.voucher_type,
# # #             gl.voucher_no, {dimension_fields}
# # #             gl.cost_center, gl.project,
# # #             gl.against_voucher_type,
# # #             gl.against_voucher,
# # #             gl.account_currency,
# # #             gl.remarks, gl.against,
# # #             gl.is_opening, `tabGL Entry`.creation gl {select_fields_with_percentage}
# # #         FROM `tabGL Entry`,
# # #         (
# # #             SELECT parent, sum(percentage_allocation) as percentage_allocation
# # #             FROM `tabDistributed Cost Center`
# # #             WHERE cost_center IN %(cost_center)s
# # #             AND parent NOT IN %(cost_center)s
# # #             GROUP BY parent
# # #         ) as DCC_allocation
# # #         WHERE company=%(company)s
# # #         {conditions}
# # #         AND posting_date <= %(to_date)s
# # #         AND cost_center = DCC_allocation.parent
# # #         """.format(
# # #             dimension_fields=dimension_fields,
# # #             select_fields_with_percentage=select_fields_with_percentage,
# # #             conditions=get_conditions(filters).replace("and cost_center in %(cost_center)s ", ""),
# # #         )


# # #     if filters.get("voucher") == "Sales Invoice":
# # #         gl_entries = frappe.db.sql(
# # #             """
# # #             select
# # #                 gl.name as gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # #                 gl.voucher_type, gl.voucher_no, {dimension_fields}
# # #                 gl.cost_center, gl.project,
# # #                 gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # #                 gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # #                 sii.qty as item_qty, sii.item_name as item_name, sii.rate as item_rate, sii.amount as item_amount
# # #             from `tabGL Entry` gl
# # #             left join `tabSales Invoice` si on si.name = gl.voucher_no
# # #             left join `tabSales Invoice Item` sii on sii.parent = si.name
# # #             where gl.voucher_type = "Sales Invoice" AND gl.account = "1310 - Debtors - TC" AND gl.company=%(company)s
# # #             {voucher_condition}
# # #             {distributed_cost_center_query}
# # #             {order_by_statement}
# # #             """.format(
# # #                 dimension_fields=dimension_fields,
# # #                 select_fields=select_fields,
# # #                 conditions=get_conditions(filters),
# # #                 distributed_cost_center_query=distributed_cost_center_query,
# # #                 order_by_statement=order_by_statement,
# # #                 voucher_condition=voucher_condition,
# # #             ),
# # #             filters,
# # #             as_dict=1,
# # #         )
# # #     elif filters.get("voucher") == "Journal Entry":
# # #         gl_entries = frappe.db.sql(
# # #             """
# # #             select
# # #                 gl.name AS gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # #                 gl.voucher_type, gl.voucher_no, {dimension_fields}
# # #                 gl.cost_center, gl.project,
# # #                 gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # #                 gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # #                 NULL AS item_qty, NULL AS item_name, NULL AS item_type, NULL AS item_rate, NULL AS item_amount
# # #             FROM `tabGL Entry` gl
# # #             WHERE gl.voucher_type = "Journal Entry" AND gl.company=%(company)s 
# # #             {distributed_cost_center_query}
# # #             {order_by_statement}
# # #             """.format(
# # #                 dimension_fields=dimension_fields,
# # #                 select_fields=select_fields,
# # #                 conditions=get_conditions(filters),
# # #                 distributed_cost_center_query=distributed_cost_center_query,
# # #                 order_by_statement=order_by_statement,
# # #             ),
# # #             filters,
# # #             as_dict=1,
# # #         )
# # # 	elif filters.get("voucher") == "All":
# # # 		gl_entries = frappe.db.sql(
# # # 			"""
# # # 			SELECT
# # # 				gl.name AS gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # # 				gl.voucher_type, gl.voucher_no, {dimension_fields}
# # # 				gl.cost_center, gl.project,
# # # 				gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # # 				gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # # 				sii.qty AS item_qty, sii.item_name AS item_name, sii.item_type AS item_type, sii.rate AS item_rate, sii.amount AS item_amount
# # # 			FROM `tabGL Entry` gl
# # # 			LEFT JOIN `tabSales Invoice` si ON si.name = gl.voucher_no
# # # 			LEFT JOIN `tabSales Invoice Item` sii ON sii.parent = si.name
# # # 			WHERE (gl.voucher_type = "Sales Invoice" OR gl.voucher_type = "Journal Entry") AND gl.company=%(company)s 
# # # 			{voucher_condition}
# # # 			{distributed_cost_center_query}
# # # 			{order_by_statement}

# # # 			UNION

# # # 			SELECT
# # # 				gl.name AS gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # # 				gl.voucher_type, gl.voucher_no, {dimension_fields}
# # # 				gl.cost_center, gl.project,
# # # 				gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # # 				gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # # 				NULL AS item_qty, NULL AS item_name, NULL AS item_type, NULL AS item_rate, NULL AS item_amount
# # # 			FROM `tabGL Entry` gl
# # # 			WHERE (gl.voucher_type = "Sales Invoice" OR gl.voucher_type = "Journal Entry") AND gl.company=%(company)s 
# # # 			{distributed_cost_center_query}
# # # 			{order_by_statement}
# # # 			""".format(
# # # 				dimension_fields=dimension_fields,
# # # 				select_fields=select_fields,
# # # 				conditions=get_conditions(filters),
# # # 				voucher_condition=voucher_condition,
# # # 				distributed_cost_center_query=distributed_cost_center_query,
# # # 				order_by_statement=order_by_statement,
# # # 			),
# # # 			filters,
# # # 			as_dict=1,
# # #     	)	
# # #     else:
# # #         # Handle other voucher types or raise an exception if needed
# # #         raise frappe.ValidationError(_("Invalid voucher type specified"))

# # #     if filters.get("presentation_currency"):
# # #         return convert_to_presentation_currency(gl_entries, currency_map, filters.get("company"))
# # #     else:
# # #         return gl_entries




# # # def get_gl_entries(filters, accounting_dimensions, voucher_filter=None):
# # # 	currency_map = get_currency(filters)
# # # 	select_fields = """, debit, credit, debit_in_account_currency,
# # # 		credit_in_account_currency """

# # # 	order_by_statement = "order by posting_date, account, creation"

# # # 	if filters.get("include_dimensions"):
# # # 		order_by_statement = "order by posting_date, creation"

# # # 	voucher_condition = f"AND gl.voucher_type = '{voucher_filter}'" if voucher_filter else ""	

# # # 	if filters.get("group_by") == "Group by Voucher":
# # # 		order_by_statement = "order by posting_date, voucher_type, voucher_no"
# # # 	if filters.get("group_by") == "Group by Account":
# # # 		order_by_statement = "order by account, posting_date, creation"

# # # 	if filters.get("include_default_book_entries"):
# # # 		filters["company_fb"] = frappe.db.get_value(
# # # 			"Company", filters.get("company"), "default_finance_book"
# # # 		)

# # # 	dimension_fields = ""
# # # 	if accounting_dimensions:
# # # 		dimension_fields = ", ".join(accounting_dimensions) + ","

# # # 	distributed_cost_center_query = ""
# # # 	if filters and filters.get("cost_center"):
# # # 		select_fields_with_percentage = """, debit*(DCC_allocation.percentage_allocation/100) as debit,
# # # 		credit*(DCC_allocation.percentage_allocation/100) as credit,
# # # 		debit_in_account_currency*(DCC_allocation.percentage_allocation/100) as debit_in_account_currency,
# # # 		credit_in_account_currency*(DCC_allocation.percentage_allocation/100) as credit_in_account_currency """

# # # 		distributed_cost_center_query = """
# # # 		UNION ALL
# # # 		SELECT name as gl_entry,
# # # 			gl.posting_date,
# # # 			gl.account,
# # # 			gl.party_type,
# # # 			gl.party,
# # # 			gl.voucher_type,
# # # 			gl.voucher_no, {dimension_fields}
# # # 			gl.cost_center, gl.project,
# # # 			gl.against_voucher_type,
# # # 			gl.against_voucher,
# # # 			gl.account_currency,
# # # 			gl.remarks, gl.against,
# # # 			gl.is_opening, `tabGL Entry`.creation gl {select_fields_with_percentage}
# # # 		FROM `tabGL Entry`,
# # # 		(
# # # 			SELECT parent, sum(percentage_allocation) as percentage_allocation
# # # 			FROM `tabDistributed Cost Center`
# # # 			WHERE cost_center IN %(cost_center)s
# # # 			AND parent NOT IN %(cost_center)s
# # # 			GROUP BY parent
# # # 		) as DCC_allocation
# # # 		WHERE company=%(company)s
# # # 		{conditions}
# # # 		AND posting_date <= %(to_date)s
# # # 		AND cost_center = DCC_allocation.parent
# # # 		""".format(
# # # 			dimension_fields=dimension_fields,
# # # 			select_fields_with_percentage=select_fields_with_percentage,
# # # 			conditions=get_conditions(filters).replace("and cost_center in %(cost_center)s ", ""),
# # # 		)
	

# # # 	if filters.get("voucher") == "Sales Invoice":
# # # 		gl_entries = frappe.db.sql(
# # # 			"""
# # # 			select
# # # 				gl.name as gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # # 				gl.voucher_type, gl.voucher_no, {dimension_fields}
# # # 				gl.cost_center, gl.project,
# # # 				gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # # 				gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # # 				sii.qty as item_qty, sii.item_name as item_name, sii.rate as item_rate, sii.amount as item_amount
# # # 			from `tabGL Entry` gl
# # # 			left join `tabSales Invoice` si on si.name = gl.voucher_no
# # # 			left join `tabSales Invoice Item` sii on sii.parent = si.name
# # # 			where gl.voucher_type = "Sales Invoice" AND gl.account = "1310 - Debtors - TC" AND gl.company=%(company)s 
# # # 			{voucher_condition}
# # # 			{distributed_cost_center_query}
# # # 			{order_by_statement}
# # # 			""".format(
# # # 				dimension_fields=dimension_fields,
# # # 				select_fields=select_fields,
# # # 				conditions=get_conditions(filters),
# # # 				distributed_cost_center_query=distributed_cost_center_query,
# # # 				order_by_statement=order_by_statement,
# # # 				voucher_condition=voucher_condition,
# # # 			),
# # # 			filters,
# # # 			as_dict=1,
# # # 		)
# # # 	elif filters.get("voucher") == "Journal Entry":
# # # 		gl_entries = frappe.db.sql(
# # # 			"""
# # # 			select
# # # 				gl.name AS gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # # 				gl.voucher_type, gl.voucher_no, {dimension_fields}
# # # 				gl.cost_center, gl.project,
# # # 				gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # # 				gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # # 				NULL AS item_qty, NULL AS item_name, NULL AS item_type, NULL AS item_rate, NULL AS item_amount
# # # 			FROM `tabGL Entry` gl
# # # 			WHERE gl.voucher_type = "Journal Entry" AND gl.company=%(company)s 
# # # 			{distributed_cost_center_query}
# # # 			{order_by_statement}
# # # 			""".format(
# # # 				dimension_fields=dimension_fields,
# # # 				select_fields=select_fields,
# # # 				conditions=get_conditions(filters),
# # # 				distributed_cost_center_query=distributed_cost_center_query,
# # # 				order_by_statement=order_by_statement,
# # # 			),
# # # 			filters,
# # # 			as_dict=1,
# # # 		)
# # # 	else:
# # #     # Handle other voucher types or raise an exception if needed
# # #     raise frappe.ValidationError(_("Invalid voucher type specified"))

# # # 	if filters.get("presentation_currency"):
# # # 		return convert_to_presentation_currency(gl_entries, currency_map, filters.get("company"))
# # # 	else:
# # # 		return gl_entries


# # def get_conditions(filters):
# # 	conditions = []

# # 	if filters.get("account"):
# # 		filters.account = get_accounts_with_children(filters.account)
# # 		conditions.append("account in %(account)s")

# # 	if filters.get("cost_center"):
# # 		filters.cost_center = get_cost_centers_with_children(filters.cost_center)
# # 		conditions.append("cost_center in %(cost_center)s")

# # 	if filters.get("voucher_no"):
# # 		conditions.append("voucher_no=%(voucher_no)s")

# # 	if filters.get("group_by") == "Group by Party" and not filters.get("party_type"):
# # 		conditions.append("party_type in ('Customer', 'Supplier')")

# # 	if filters.get("party_type"):
# # 		conditions.append("party_type=%(party_type)s")

# # 	if filters.get("party"):
# # 		conditions.append("party in %(party)s")

# # 	if not (
# # 		filters.get("account")
# # 		or filters.get("party")
# # 		or filters.get("group_by") in ["Group by Account", "Group by Party"]
# # 	):
# # 		conditions.append("posting_date >=%(from_date)s")

# # 	conditions.append("(posting_date <=%(to_date)s or is_opening = 'Yes')")

# # 	if filters.get("project"):
# # 		conditions.append("project in %(project)s")

# # 	if filters.get("finance_book"):
# # 		if filters.get("include_default_book_entries"):
# # 			conditions.append(
# # 				"(finance_book in (%(finance_book)s, %(company_fb)s, '') OR finance_book IS NULL)"
# # 			)
# # 		else:
# # 			conditions.append("finance_book in (%(finance_book)s)")

# # 	if not filters.get("show_cancelled_entries"):
# # 		conditions.append("is_cancelled = 0")

# # 	from frappe.desk.reportview import build_match_conditions

# # 	match_conditions = build_match_conditions("GL Entry")

# # 	if match_conditions:
# # 		conditions.append(match_conditions)

# # 	if filters.get("include_dimensions"):
# # 		accounting_dimensions = get_accounting_dimensions(as_list=False)

# # 		if accounting_dimensions:
# # 			for dimension in accounting_dimensions:
# # 				if not dimension.disabled:
# # 					if filters.get(dimension.fieldname):
# # 						if frappe.get_cached_value("DocType", dimension.document_type, "is_tree"):
# # 							filters[dimension.fieldname] = get_dimension_with_children(
# # 								dimension.document_type, filters.get(dimension.fieldname)
# # 							)
# # 							conditions.append("{0} in %({0})s".format(dimension.fieldname))
# # 						else:
# # 							conditions.append("{0} in (%({0})s)".format(dimension.fieldname))

# # 	return "and {}".format(" and ".join(conditions)) if conditions else ""


# # def get_accounts_with_children(accounts):
# # 	if not isinstance(accounts, list):
# # 		accounts = [d.strip() for d in accounts.strip().split(",") if d]

# # 	all_accounts = []
# # 	for d in accounts:
# # 		if frappe.db.exists("Account", d):
# # 			lft, rgt = frappe.db.get_value("Account", d, ["lft", "rgt"])
# # 			children = frappe.get_all("Account", filters={"lft": [">=", lft], "rgt": ["<=", rgt]})
# # 			all_accounts += [c.name for c in children]
# # 		else:
# # 			frappe.throw(_("Account: {0} does not exist").format(d))

# # 	return list(set(all_accounts))


# # def get_data_with_opening_closing(filters, account_details, accounting_dimensions, gl_entries):
# # 	data = []

# # 	gle_map = initialize_gle_map(gl_entries, filters)

# # 	totals, entries = get_accountwise_gle(filters, accounting_dimensions, gl_entries, gle_map)

# # 	# Opening for filtered account
# # 	data.append(totals.opening)

# # 	if filters.get("group_by") != "Group by Voucher (Consolidated)":
# # 		for acc, acc_dict in iteritems(gle_map):
# # 			# acc
# # 			if acc_dict.entries:
# # 				# opening
# # 				data.append({})
# # 				if filters.get("group_by") != "Group by Voucher":
# # 					data.append(acc_dict.totals.opening)

# # 				data += acc_dict.entries

# # 				# totals
# # 				data.append(acc_dict.totals.total)

# # 				# closing
# # 				if filters.get("group_by") != "Group by Voucher":
# # 					data.append(acc_dict.totals.closing)
# # 		data.append({})
# # 	else:
# # 		data += entries

# # 	# totals
# # 	data.append(totals.total)

# # 	# closing
# # 	data.append(totals.closing)

# # 	return data


# # def get_totals_dict():
# # 	def _get_debit_credit_dict(label):
# # 		return _dict(
# # 			account="'{0}'".format(label),
# # 			debit=0.0,
# # 			credit=0.0,
# # 			debit_in_account_currency=0.0,
# # 			credit_in_account_currency=0.0,
# # 		)

# # 	return _dict(
# # 		opening=_get_debit_credit_dict(TRANSLATIONS.OPENING),
# # 		total=_get_debit_credit_dict(TRANSLATIONS.TOTAL),
# # 		closing=_get_debit_credit_dict(TRANSLATIONS.CLOSING_TOTAL),
# # 	)


# # def group_by_field(group_by):
# # 	if group_by == "Group by Party":
# # 		return "party"
# # 	elif group_by in ["Group by Voucher (Consolidated)", "Group by Account"]:
# # 		return "account"
# # 	else:
# # 		return "voucher_no"


# # def initialize_gle_map(gl_entries, filters):
# # 	gle_map = OrderedDict()
# # 	group_by = group_by_field(filters.get("group_by"))

# # 	for gle in gl_entries:
# # 		gle_map.setdefault(gle.get(group_by), _dict(totals=get_totals_dict(), entries=[]))
# # 	return gle_map


# # def get_accountwise_gle(filters, accounting_dimensions, gl_entries, gle_map):
# # 	totals = get_totals_dict()
# # 	entries = []
# # 	consolidated_gle = OrderedDict()
# # 	group_by = group_by_field(filters.get("group_by"))
# # 	group_by_voucher_consolidated = filters.get("group_by") == "Group by Voucher (Consolidated)"

# # 	if filters.get("show_net_values_in_party_account"):
# # 		account_type_map = get_account_type_map(filters.get("company"))

# # 	def update_value_in_dict(data, key, gle):
# # 		data[key].debit += gle.debit
# # 		data[key].credit += gle.credit

# # 		data[key].debit_in_account_currency += gle.debit_in_account_currency
# # 		data[key].credit_in_account_currency += gle.credit_in_account_currency

# # 		if filters.get("show_net_values_in_party_account") and account_type_map.get(
# # 			data[key].account
# # 		) in ("Receivable", "Payable"):
# # 			net_value = data[key].debit - data[key].credit
# # 			net_value_in_account_currency = (
# # 				data[key].debit_in_account_currency - data[key].credit_in_account_currency
# # 			)

# # 			if net_value < 0:
# # 				dr_or_cr = "credit"
# # 				rev_dr_or_cr = "debit"
# # 			else:
# # 				dr_or_cr = "debit"
# # 				rev_dr_or_cr = "credit"

# # 			data[key][dr_or_cr] = abs(net_value)
# # 			data[key][dr_or_cr + "_in_account_currency"] = abs(net_value_in_account_currency)
# # 			data[key][rev_dr_or_cr] = 0
# # 			data[key][rev_dr_or_cr + "_in_account_currency"] = 0

# # 		if data[key].against_voucher and gle.against_voucher:
# # 			data[key].against_voucher += ", " + gle.against_voucher

# # 	from_date, to_date = getdate(filters.from_date), getdate(filters.to_date)
# # 	show_opening_entries = filters.get("show_opening_entries")

# # 	for gle in gl_entries:
# # 		group_by_value = gle.get(group_by)

# # 		if gle.posting_date < from_date or (cstr(gle.is_opening) == "Yes" and not show_opening_entries):
# # 			if not group_by_voucher_consolidated:
# # 				update_value_in_dict(gle_map[group_by_value].totals, "opening", gle)
# # 				update_value_in_dict(gle_map[group_by_value].totals, "closing", gle)

# # 			update_value_in_dict(totals, "opening", gle)
# # 			update_value_in_dict(totals, "closing", gle)

# # 		elif gle.posting_date <= to_date:
# # 			if not group_by_voucher_consolidated:
# # 				update_value_in_dict(gle_map[group_by_value].totals, "total", gle)
# # 				update_value_in_dict(gle_map[group_by_value].totals, "closing", gle)
# # 				update_value_in_dict(totals, "total", gle)
# # 				update_value_in_dict(totals, "closing", gle)

# # 				gle_map[group_by_value].entries.append(gle)

# # 			elif group_by_voucher_consolidated:
# # 				keylist = [
# # 					gle.get("voucher_type"),
# # 					gle.get("voucher_no"),
# # 					gle.get("account"),
# # 					gle.get("party_type"),
# # 					gle.get("party"),
# # 				]
# # 				if filters.get("include_dimensions"):
# # 					for dim in accounting_dimensions:
# # 						keylist.append(gle.get(dim))
# # 					keylist.append(gle.get("cost_center"))

# # 				key = tuple(keylist)
# # 				if key not in consolidated_gle:
# # 					consolidated_gle.setdefault(key, gle)
# # 				else:
# # 					update_value_in_dict(consolidated_gle, key, gle)

# # 	for key, value in consolidated_gle.items():
# # 		update_value_in_dict(totals, "total", value)
# # 		update_value_in_dict(totals, "closing", value)
# # 		entries.append(value)

# # 	return totals, entries


# # def get_account_type_map(company):
# # 	account_type_map = frappe._dict(
# # 		frappe.get_all(
# # 			"Account", fields=["name", "account_type"], filters={"company": company}, as_list=1
# # 		)
# # 	)

# # 	return account_type_map


# # def get_result_as_list(data, filters):
# # 	balance, balance_in_account_currency = 0, 0
# # 	inv_details = get_supplier_invoice_details()

# # 	for d in data:
# # 		if not d.get("posting_date"):
# # 			balance, balance_in_account_currency = 0, 0

# # 		balance = get_balance(d, balance, "debit", "credit")
# # 		d["balance"] = balance

# # 		d["account_currency"] = filters.account_currency
# # 		d["bill_no"] = inv_details.get(d.get("against_voucher"), "")

# # 	return data


# # def get_supplier_invoice_details():
# # 	inv_details = {}
# # 	for d in frappe.db.sql(
# # 		""" select name, bill_no from `tabPurchase Invoice`
# # 		where docstatus = 1 and bill_no is not null and bill_no != '' """,
# # 		as_dict=1,
# # 	):
# # 		inv_details[d.name] = d.bill_no

# # 	return inv_details


# # def get_balance(row, balance, debit_field, credit_field):
# # 	balance += row.get(debit_field, 0) - row.get(credit_field, 0)

# # 	return balance


# # def get_columns(filters):
# # 	if filters.get("presentation_currency"):
# # 		currency = filters["presentation_currency"]
# # 	else:
# # 		if filters.get("company"):
# # 			currency = get_company_currency(filters["company"])
# # 		else:
# # 			company = get_default_company()
# # 			currency = get_company_currency(company)

# # 	columns = [
# # 		{
# # 			"label": _("GL Entry"),
# # 			"fieldname": "gl_entry",
# # 			"fieldtype": "Link",
# # 			"options": "GL Entry",
# # 			"hidden": 1,
# # 		},
# # 		{"label": _("Posting Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 90},
# # 		{
# # 			"label": _("Account"),
# # 			"fieldname": "account",
# # 			"fieldtype": "Link",
# # 			"options": "Account",
# # 			"width": 180,
# # 		},
# # 		{
# # 			"label": _("Debit ({0})").format(currency),
# # 			"fieldname": "debit",
# # 			"fieldtype": "Float",
# # 			"width": 100,
# # 		},
# # 		{
# # 			"label": _("Credit ({0})").format(currency),
# # 			"fieldname": "credit",
# # 			"fieldtype": "Float",
# # 			"width": 100,
# # 		},
# # 		{
# # 			"label": _("Balance ({0})").format(currency),
# # 			"fieldname": "balance",
# # 			"fieldtype": "Float",
# # 			"width": 130,
# # 		},
# # 	]

# # 	columns.extend(
# # 		[
# # 			{"label": _("Voucher Type"), "fieldname": "voucher_type", "width": 120},
# # 			{
# # 				"label": _("Voucher No"),
# # 				"fieldname": "voucher_no",
# # 				"fieldtype": "Dynamic Link",
# # 				"options": "voucher_type",
# # 				"width": 180,
# # 			},
# # 			{
# # 				"label": _("Item Name"),
# # 				"fieldname": "item_name",
# # 				"fieldtype": "Data",
# # 				# "options": "voucher_type",
# # 				"width": 80,
# # 			},
# # 			{
# # 				"label": _("Item Type"),
# # 				"fieldname": "item_type",
# # 				"fieldtype": "Data",
# # 				# "options": "voucher_type",
# # 				"width": 80,
# # 			},
# # 			{
# # 				"label": _("Item Qty"),
# # 				"fieldname": "item_qty",
# # 				"fieldtype": "Float",
# # 				# "options": "voucher_type",
# # 				"width": 80,
# # 			},
# # 			{
# # 				"label": _("Item Rate"),
# # 				"fieldname": "item_rate",
# # 				"fieldtype": "Currency",
# # 				# "options": "voucher_type",
# # 				"width": 80,
# # 			},
# # 			{"label": _("Against Account"), "fieldname": "against", "width": 120},
# # 			{"label": _("Party Type"), "fieldname": "party_type", "width": 100},
# # 			{"label": _("Party"), "fieldname": "party", "width": 100},
# # 			{"label": _("Project"), "options": "Project", "fieldname": "project", "width": 100},
# # 		]
# # 	)

# # 	if filters.get("include_dimensions"):
# # 		for dim in get_accounting_dimensions(as_list=False):
# # 			columns.append(
# # 				{"label": _(dim.label), "options": dim.label, "fieldname": dim.fieldname, "width": 100}
# # 			)
# # 		columns.append(
# # 			{"label": _("Cost Center"), "options": "Cost Center", "fieldname": "cost_center", "width": 100}
# # 		)

# # 	columns.extend(
# # 		[
# # 			{"label": _("Against Voucher Type"), "fieldname": "against_voucher_type", "width": 100},
# # 			{
# # 				"label": _("Against Voucher"),
# # 				"fieldname": "against_voucher",
# # 				"fieldtype": "Dynamic Link",
# # 				"options": "against_voucher_type",
# # 				"width": 100,
# # 			},
# # 			{"label": _("Supplier Invoice No"), "fieldname": "bill_no", "fieldtype": "Data", "width": 100},
# # 			{"label": _("Remarks"), "fieldname": "remarks", "width": 400},
# # 		]
# # 	)

# # 	return columns






# I want to create a script report for my erpnext site in which what I want is I want to fetch data from Sales Invoice and Sales Invoice Item Table what I want is fetch these fields 

# from collections import OrderedDict

# import frappe
# from frappe import _, _dict
# from frappe.utils import cstr, getdate
# from six import iteritems

# from erpnext import get_company_currency, get_default_company
# from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import (
#     get_accounting_dimensions,
#     get_dimension_with_children,
# )
# from erpnext.accounts.report.financial_statements import get_cost_centers_with_children
# from erpnext.accounts.report.utils import convert_to_presentation_currency, get_currency
# from erpnext.accounts.utils import get_account_currency


# # to cache translations
# TRANSLATIONS = frappe._dict()


# def execute(filters=None):
#     if not filters:
#         return [], []

#     account_details = {}

#     if filters and filters.get("print_in_account_currency") and not filters.get("account"):
#         frappe.throw(_("Select an account to print in account currency"))

#     for acc in frappe.db.sql("""select name, is_group from tabAccount""", as_dict=1):
#         account_details.setdefault(acc.name, acc)

#     if filters.get("party"):
#         filters.party = frappe.parse_json(filters.get("party"))

#     validate_filters(filters, account_details)

#     validate_party(filters)

#     filters = set_account_currency(filters)

#     columns = get_columns(filters)

#     update_translations()

#     res = get_result(filters, account_details)

#     return columns, res


# def update_translations():
#     TRANSLATIONS.update(
#         dict(
#             OPENING=_("Opening"),
#             TOTAL=_("Total"),
#             CLOSING_TOTAL=_("Closing (Opening + Total)"),
#         )
#     )


# def validate_filters(filters, account_details):
#     if not filters.get("company"):
#         frappe.throw(_("{0} is mandatory").format(_("Company")))

#     if not filters.get("from_date") and not filters.get("to_date"):
#         frappe.throw(
#             _("{0} and {1} are mandatory").format(
#                 frappe.bold(_("From Date")), frappe.bold(_("To Date"))
#             )
#         )

#     if filters.get("account"):
#         filters.account = frappe.parse_json(filters.get("account"))
#         for account in filters.account:
#             if not account_details.get(account):
#                 frappe.throw(_("Account {0} does not exist").format(account))

#     if filters.get("account") and filters.get("group_by") == "Group by Account":
#         filters.account = frappe.parse_json(filters.get("account"))
#         for account in filters.account:
#             if account_details[account].is_group == 0:
#                 frappe.throw(
#                     _("Can not filter based on Child Account, if grouped by Account")
#                 )

#     if filters.get("voucher_no") and filters.get("group_by") in [
#         "Group by Voucher"
#     ]:
#         frappe.throw(
#             _("Can not filter based on Voucher No, if grouped by Voucher")
#         )

#     if filters.from_date > filters.to_date:
#         frappe.throw(_("From Date must be before To Date"))

#     if filters.get("project"):
#         filters.project = frappe.parse_json(filters.get("project"))

#     if filters.get("cost_center"):
#         filters.cost_center = frappe.parse_json(filters.get("cost_center"))


# def validate_party(filters):
#     party_type, party = filters.get("party_type"), filters.get("party")

#     if party and party_type:
#         for d in party:
#             if not frappe.db.exists(party_type, d):
#                 frappe.throw(_("Invalid {0}: {1}").format(party_type, d))


# def set_account_currency(filters):
#     if filters.get("account") or (
#         filters.get("party") and len(filters.party) == 1
#     ):
#         filters["company_currency"] = frappe.get_cached_value(
#             "Company", filters.company, "default_currency"
#         )
#         account_currency = None

#         if filters.get("account"):
#             if len(filters.get("account")) == 1:
#                 account_currency = get_account_currency(filters.account[0])
#             else:
#                 currency = get_account_currency(filters.account[0])
#                 is_same_account_currency = True
#                 for account in filters.get("account"):
#                     if get_account_currency(account) != currency:
#                         is_same_account_currency = False
#                         break

#                 if is_same_account_currency:
#                     account_currency = currency

#         elif filters.get("party"):
#             gle_currency = frappe.db.get_value(
#                 "GL Entry",
#                 {
#                     "party_type": filters.party_type,
#                     "party": filters.party[0],
#                     "company": filters.company,
#                 },
#                 "account_currency",
#             )

#             if gle_currency:
#                 account_currency = gle_currency
#             else:
#                 account_currency = (
#                     None
#                     if filters.party_type
#                     in ["Employee", "Student", "Shareholder", "Member"]
#                     else frappe.db.get_value(
#                         filters.party_type, filters.party[0], "default_currency"
#                     )
#                 )

#         filters["account_currency"] = account_currency or filters.company_currency
#         if (
#             filters.account_currency != filters.company_currency
#             and not filters.presentation_currency
#         ):
#             filters.presentation_currency = filters.account_currency

#     return filters


# def get_result(filters, account_details):
#     accounting_dimensions = []
#     if filters.get("include_dimensions"):
#         accounting_dimensions = get_accounting_dimensions()

#     gl_entries = get_gl_entries(filters, accounting_dimensions)

#     data = get_data_with_opening_closing(
#         filters, account_details, accounting_dimensions, gl_entries
#     )

#     result = get_result_as_list(
#         filters, data, account_details, accounting_dimensions
#     )

#     return result


# def get_data_with_opening_closing(
#     filters, account_details, accounting_dimensions, gl_entries
# ):
#     currency_map = get_currency(filters)
#     opening_closing_map = {}
#     if filters.get("show_opening"):
#         opening_closing_map = get_opening_closing_map(
#             filters, account_details, accounting_dimensions
#         )
#     data = OrderedDict()
#     for row in gl_entries:
#         if row.get("is_opening"):
#             continue
#         if row.get("against"):
#             voucher_key = cstr(row.get("against_voucher_type")) + "-" + cstr(
#                 row.get("against_voucher")
#             )
#         else:
#             voucher_key = cstr(row.get("voucher_type")) + "-" + cstr(
#                 row.get("voucher_no")
#             )

#         if voucher_key not in data:
#             data[voucher_key] = get_empty_row(
#                 filters, account_details, accounting_dimensions
#             )

#         set_row_data(data[voucher_key], row, filters, currency_map)

#     for key, row in iteritems(data):
#         if filters.get("show_opening") and key in opening_closing_map:
#             set_opening_closing_values(row, opening_closing_map[key])

#         if filters.get("show_closing"):
#             calculate_closing_values(row)

#     return data


# def get_empty_row(filters, account_details, accounting_dimensions):
#     row = _dict(
#         {
#             "account": _("Total"),
#             "posting_date": None,
#             "debit": 0,
#             "credit": 0,
#             "account_currency": filters.get("account_currency"),
#             "remarks": "",
#             "voucher_type": None,
#             "voucher_no": None,
#         }
#     )
#     for dimension in accounting_dimensions:
#         row[dimension] = ""
#     return row


# def set_opening_closing_values(row, opening_closing_row):
#     for field in ["debit", "credit"]:
#         row[field] = (
#             opening_closing_row[field]
#             if opening_closing_row[field]
#             else row[field]
#         )


# def calculate_closing_values(row):
#     row.debit_in_account_currency = row.debit
#     row.credit_in_account_currency = row.credit


# def get_result_as_list(filters, data, account_details, accounting_dimensions):
#     result = []
#     for row in iteritems(data):
#         result.append(row[1])

#     if filters.get("group_by") == "Group by Voucher":
#         return result

#     if filters.get("group_by") == "Group by Account":
#         result.append(
#             {
#                 "account": _(
#                     "{0} (Total)".format(filters.get("account") or _("Total"))
#                 ),
#                 "debit": sum(
#                     [row.debit for row in result if not row.is_opening]
#                 ),
#                 "credit": sum(
#                     [row.credit for row in result if not row.is_opening]
#                 ),
#                 "debit_in_account_currency": sum(
#                     [row.debit_in_account_currency for row in result]
#                 ),
#                 "credit_in_account_currency": sum(
#                     [row.credit_in_account_currency for row in result]
#                 ),
#             }
#         )

#     return result


# def set_row_data(row, row_data, filters, currency_map):
#     row.update(row_data)

#     if filters.get("print_in_account_currency"):
#         row.debit_in_account_currency = row.debit
#         row.credit_in_account_currency = row.credit

#     if filters.get("presentation_currency"):
#         if currency_map:
#             row.account_currency = currency_map[row.account_currency]

#         row.debit = flt(row.debit) * row.conversion_rate
#         row.credit = flt(row.credit) * row.conversion_rate
#         row.debit_in_account_currency = flt(row.debit_in_account_currency) * row.conversion_rate
#         row.credit_in_account_currency = flt(row.credit_in_account_currency) * row.conversion_rate


# def get_gl_entries(filters, accounting_dimensions):
#     currency_map = get_currency(filters)
#     select_fields = """
#         gl.name as gl_entry, gl.posting_date as posting_date, gl.account, gl.party_type, gl.party,
#         gl.voucher_type, gl.voucher_no, {dimension_fields}
#         gl.cost_center, gl.project,
#         gl.against_voucher_type, gl.against_voucher, gl.account_currency,
#         gl.remarks, gl.against, gl.is_opening, gl.creation,
#         si.name as sales_invoice_name,
#         sii.qty as item_qty,
#         sii.item_name as item_name,
#         sii.rate as item_rate,
#         sii.amount as item_amount,
#         sii.item_type as item_type,
#         je.cheque_no as journal_entry_cheque_no,
#         je.cheque_date as journal_entry_cheque_date
#     """.format(
#         dimension_fields=", ".join(accounting_dimensions) + "," if accounting_dimensions else ""
#     )

#     order_by_statement = "gl.posting_date, gl.creation"

#     distributed_cost_center_query = ""  # Define the variable here

#     if filters and filters.get("cost_center"):
#         select_fields_with_percentage = """
#             , debit*(DCC_allocation.percentage_allocation/100) as debit,
#             credit*(DCC_allocation.percentage_allocation/100) as credit,
#             debit_in_account_currency*(DCC_allocation.percentage_allocation/100) as debit_in_account_currency,
#             credit_in_account_currency*(DCC_allocation.percentage_allocation/100) as credit_in_account_currency
#         """

#         distributed_cost_center_query = """
#             UNION ALL
#             SELECT name as gl_entry,
#                 posting_date,
#                 account,
#                 party_type,
#                 party,
#                 voucher_type,
#                 voucher_no, {dimension_fields}
#                 cost_center, project,
#                 against_voucher_type,
#                 against_voucher,
#                 account_currency,
#                 remarks, against,
#                 is_opening, `tabGL Entry`.creation {select_fields_with_percentage}
#             FROM `tabGL Entry`,
#             (
#                 SELECT parent, sum(percentage_allocation) as percentage_allocation
#                 FROM `tabDistributed Cost Center`
#                 WHERE cost_center IN %(cost_center)s
#                 AND parent NOT IN %(cost_center)s
#                 GROUP BY parent
#             ) as DCC_allocation
#             WHERE company=%(company)s
#             {conditions}
#             AND posting_date <= %(to_date)s
#             AND cost_center = DCC_allocation.parent
#         """.format(
#             dimension_fields=", ".join(accounting_dimensions) if accounting_dimensions else "",
#             select_fields_with_percentage=select_fields_with_percentage,
#             conditions=get_conditions(filters).replace("and cost_center in %(cost_center)s ", ""),
#         )

#     gl_entries = frappe.db.sql(
#         """
#         SELECT {select_fields}
#         FROM `tabGL Entry` gl
#         LEFT JOIN `tabSales Invoice` si ON gl.voucher_no = si.name AND gl.voucher_type = 'Sales Invoice'
#         LEFT JOIN `tabSales Invoice Item` sii ON sii.parent = si.name
#         LEFT JOIN `tabJournal Entry` je ON gl.voucher_no = je.name AND gl.voucher_type = 'Journal Entry'
#         WHERE gl.company=%(company)s {conditions}
        
#         {distributed_cost_center_query}
        
#         ORDER BY {order_by_statement}
#         """.format(
#             select_fields=select_fields,
#             distributed_cost_center_query=distributed_cost_center_query,
#             conditions=get_conditions(filters),
#             order_by_statement=order_by_statement,
#         ),
#         filters,
#         as_dict=1,
#     )

#     return gl_entries


# def get_conditions(filters):
#     conditions = []

#     if filters.get("account"):
#         conditions.append("gl.account in %(account)s")

#     if filters.get("from_date") and filters.get("to_date"):
#         conditions.append("gl.posting_date >= %(from_date)s")
#         conditions.append("gl.posting_date <= %(to_date)s")

#     if filters.get("cost_center"):
#         conditions.append("cost_center in %(cost_center)s")

#     if filters.get("project"):
#         conditions.append("project in %(project)s")

#     if filters.get("party"):
#         conditions.append("party_type in %(party_type)s")
#         conditions.append("party in %(party)s")

#     if filters.get("voucher_no"):
#         conditions.append("voucher_no in %(voucher_no)s")

#     return " and ".join(conditions)


# def get_columns(filters):
#     columns = [
#         _("Posting Date") + ":Date:100",
#         _("Account") + "::120",
#         _("Debit") + ":Currency/currency:120",
#         _("Credit") + ":Currency/currency:120",
#         _("Remarks") + "::200",
#         _("Voucher Type") + "::150",
#         _("Voucher No") + "::100",
#     ]

#     if filters.get("show_opening"):
#         columns += [
#             _("Opening Debit") + ":Currency/currency:120",
#             _("Opening Credit") + ":Currency/currency:120",
#         ]

#     if filters.get("show_closing"):
#         columns += [
#             _("Closing Debit") + ":Currency/currency:120",
#             _("Closing Credit") + ":Currency/currency:120",
#         ]

#     return columns






# # from collections import OrderedDict

# # import frappe
# # from frappe import _, _dict
# # from frappe.utils import cstr, getdate
# # from six import iteritems

# # from erpnext import get_company_currency, get_default_company
# # from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import (
# # 	get_accounting_dimensions,
# # 	get_dimension_with_children,
# # )
# # from erpnext.accounts.report.financial_statements import get_cost_centers_with_children
# # from erpnext.accounts.report.utils import convert_to_presentation_currency, get_currency
# # from erpnext.accounts.utils import get_account_currency

# # # to cache translations
# # TRANSLATIONS = frappe._dict()


# # def execute(filters=None):
# # 	if not filters:
# # 		return [], []

# # 	account_details = {}

# # 	if filters and filters.get("print_in_account_currency") and not filters.get("account"):
# # 		frappe.throw(_("Select an account to print in account currency"))

# # 	for acc in frappe.db.sql("""select name, is_group from tabAccount""", as_dict=1):
# # 		account_details.setdefault(acc.name, acc)

# # 	if filters.get("party"):
# # 		filters.party = frappe.parse_json(filters.get("party"))

# # 	validate_filters(filters, account_details)

# # 	validate_party(filters)

# # 	filters = set_account_currency(filters)

# # 	columns = get_columns(filters)

# # 	update_translations()

# # 	res = get_result(filters, account_details)

# # 	return columns, res


# # def update_translations():
# # 	TRANSLATIONS.update(
# # 		dict(OPENING=_("Opening"), TOTAL=_("Total"), CLOSING_TOTAL=_("Closing (Opening + Total)"))
# # 	)


# # def validate_filters(filters, account_details):
# # 	if not filters.get("company"):
# # 		frappe.throw(_("{0} is mandatory").format(_("Company")))

# # 	if not filters.get("from_date") and not filters.get("to_date"):
# # 		frappe.throw(
# # 			_("{0} and {1} are mandatory").format(frappe.bold(_("From Date")), frappe.bold(_("To Date")))
# # 		)

# # 	if filters.get("account"):
# # 		filters.account = frappe.parse_json(filters.get("account"))
# # 		for account in filters.account:
# # 			if not account_details.get(account):
# # 				frappe.throw(_("Account {0} does not exists").format(account))

# # 	if filters.get("account") and filters.get("group_by") == "Group by Account":
# # 		filters.account = frappe.parse_json(filters.get("account"))
# # 		for account in filters.account:
# # 			if account_details[account].is_group == 0:
# # 				frappe.throw(_("Can not filter based on Child Account, if grouped by Account"))

# # 	if filters.get("voucher_no") and filters.get("group_by") in ["Group by Voucher"]:
# # 		frappe.throw(_("Can not filter based on Voucher No, if grouped by Voucher"))

# # 	if filters.from_date > filters.to_date:
# # 		frappe.throw(_("From Date must be before To Date"))

# # 	if filters.get("project"):
# # 		filters.project = frappe.parse_json(filters.get("project"))

# # 	if filters.get("cost_center"):
# # 		filters.cost_center = frappe.parse_json(filters.get("cost_center"))


# # def validate_party(filters):
# # 	party_type, party = filters.get("party_type"), filters.get("party")

# # 	if party and party_type:
# # 		for d in party:
# # 			if not frappe.db.exists(party_type, d):
# # 				frappe.throw(_("Invalid {0}: {1}").format(party_type, d))


# # def set_account_currency(filters):
# # 	if filters.get("account") or (filters.get("party") and len(filters.party) == 1):
# # 		filters["company_currency"] = frappe.get_cached_value(
# # 			"Company", filters.company, "default_currency"
# # 		)
# # 		account_currency = None

# # 		if filters.get("account"):
# # 			if len(filters.get("account")) == 1:
# # 				account_currency = get_account_currency(filters.account[0])
# # 			else:
# # 				currency = get_account_currency(filters.account[0])
# # 				is_same_account_currency = True
# # 				for account in filters.get("account"):
# # 					if get_account_currency(account) != currency:
# # 						is_same_account_currency = False
# # 						break

# # 				if is_same_account_currency:
# # 					account_currency = currency

# # 		elif filters.get("party"):
# # 			gle_currency = frappe.db.get_value(
# # 				"GL Entry",
# # 				{"party_type": filters.party_type, "party": filters.party[0], "company": filters.company},
# # 				"account_currency",
# # 			)

# # 			if gle_currency:
# # 				account_currency = gle_currency
# # 			else:
# # 				account_currency = (
# # 					None
# # 					if filters.party_type in ["Employee", "Student", "Shareholder", "Member"]
# # 					else frappe.db.get_value(filters.party_type, filters.party[0], "default_currency")
# # 				)

# # 		filters["account_currency"] = account_currency or filters.company_currency
# # 		if filters.account_currency != filters.company_currency and not filters.presentation_currency:
# # 			filters.presentation_currency = filters.account_currency

# # 	return filters


# # def get_result(filters, account_details):
# # 	accounting_dimensions = []
# # 	if filters.get("include_dimensions"):
# # 		accounting_dimensions = get_accounting_dimensions()

# # 	gl_entries = get_gl_entries(filters, accounting_dimensions)

# # 	data = get_data_with_opening_closing(filters, account_details, accounting_dimensions, gl_entries)

# # 	result = get_result_as_list(data, filters)

# # 	return result


# # def get_gl_entries(filters, accounting_dimensions):
# # 	currency_map = get_currency(filters)
# # 	select_fields = """, debit, credit, debit_in_account_currency,
# # 		credit_in_account_currency """

# # 	order_by_statement = "order by posting_date, account, creation"

# # 	if filters.get("include_dimensions"):
# # 		order_by_statement = "order by posting_date, creation"

# # 	if filters.get("group_by") == "Group by Voucher":
# # 		order_by_statement = "order by posting_date, voucher_type, voucher_no"
# # 	if filters.get("group_by") == "Group by Account":
# # 		order_by_statement = "order by account, posting_date, creation"

# # 	if filters.get("include_default_book_entries"):
# # 		filters["company_fb"] = frappe.db.get_value(
# # 			"Company", filters.get("company"), "default_finance_book"
# # 		)

# # 	dimension_fields = ""
# # 	if accounting_dimensions:
# # 		dimension_fields = ", ".join(accounting_dimensions) + ","

# # 	distributed_cost_center_query = ""
# # 	if filters and filters.get("cost_center"):
# # 		select_fields_with_percentage = """, debit*(DCC_allocation.percentage_allocation/100) as debit,
# # 		credit*(DCC_allocation.percentage_allocation/100) as credit,
# # 		debit_in_account_currency*(DCC_allocation.percentage_allocation/100) as debit_in_account_currency,
# # 		credit_in_account_currency*(DCC_allocation.percentage_allocation/100) as credit_in_account_currency """

# # 		distributed_cost_center_query = """
# # 		UNION ALL
# # 		SELECT name as gl_entry,
# # 			posting_date,
# # 			account,
# # 			party_type,
# # 			party,
# # 			voucher_type,
# # 			voucher_no, {dimension_fields}
# # 			cost_center, project,
# # 			against_voucher_type,
# # 			against_voucher,
# # 			account_currency,
# # 			remarks, against,
# # 			is_opening, `tabGL Entry`.creation {select_fields_with_percentage}
# # 		FROM `tabGL Entry`,
# # 		(
# # 			SELECT parent, sum(percentage_allocation) as percentage_allocation
# # 			FROM `tabDistributed Cost Center`
# # 			WHERE cost_center IN %(cost_center)s
# # 			AND parent NOT IN %(cost_center)s
# # 			GROUP BY parent
# # 		) as DCC_allocation
# # 		WHERE company=%(company)s
# # 		{conditions}
# # 		AND posting_date <= %(to_date)s
# # 		AND cost_center = DCC_allocation.parent
# # 		""".format(
# # 			dimension_fields=dimension_fields,
# # 			select_fields_with_percentage=select_fields_with_percentage,
# # 			conditions=get_conditions(filters).replace("and cost_center in %(cost_center)s ", ""),
# # 		)

# # 	gl_entries = frappe.db.sql(
# # 		"""
# # 		select
# # 			gl.name as gl_entry, gl.posting_date as posting_date, gl.account, gl.party_type, gl.party,
# # 			gl.voucher_type, gl.voucher_no, {dimension_fields}
# # 			gl.cost_center, gl.project,
# # 			gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # 			gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # 			si.name as sales_invoice_name,
# # 			sii.qty as item_qty,
# # 			sii.item_name as item_name,
# # 			sii.rate as item_rate,
# # 			sii.amount as item_amount,
# # 			sii.item_type as item_type,
# # 			je.cheque_no as journal_entry_cheque_no,
# # 			je.cheque_date as journal_entry_cheque_date
# # 		from `tabGL Entry` gl
# # 		LEFT JOIN
# # 			`tabSales Invoice` si ON gl.voucher_no = si.name AND gl.voucher_type = 'Sales Invoice'
# # 		LEFT JOIN
# # 			`tabSales Invoice Item` sii ON sii.parent = si.name
# # 		LEFT JOIN
# # 			`tabJournal Entry` je ON gl.voucher_no = je.name AND gl.voucher_type = 'Journal Entry'	
# # 		WHERE
# # 			(gl.voucher_type = 'Sales Invoice' OR gl.voucher_type = 'Journal Entry') AND gl.account = 'Debtors - SL'
# # 			AND gl.company=%(company)s {conditions}
		
# # 		{distributed_cost_center_query}
# # 		{order_by_statement}
# # 		""".format(
# # 			dimension_fields=dimension_fields,
# # 			select_fields=select_fields,
# # 			conditions=new_conditions(filters),
# # 			distributed_cost_center_query=distributed_cost_center_query,
# # 			order_by_statement=order_by_statement,
			
# # 		),
# # 		filters,
# # 		as_dict=1,
# # 	)

# # 	if filters.get("presentation_currency"):
# # 		return convert_to_presentation_currency(gl_entries, currency_map, filters.get("company"))
# # 	else:
# # 		return gl_entries


# # def get_conditions(filters):
# # 	conditions = []

# # 	if filters.get("account"):
# # 		filters.account = get_accounts_with_children(filters.account)
# # 		conditions.append("account in %(account)s")

# # 	if filters.get("cost_center"):
# # 		filters.cost_center = get_cost_centers_with_children(filters.cost_center)
# # 		conditions.append("cost_center in %(cost_center)s")

# # 	if filters.get("voucher_no"):
# # 		conditions.append("voucher_no=%(voucher_no)s")

# # 	if filters.get("group_by") == "Group by Party" and not filters.get("party_type"):
# # 		conditions.append("party_type in ('Customer', 'Supplier')")

# # 	if filters.get("party_type"):
# # 		conditions.append("party_type=%(party_type)s")

# # 	if filters.get("party"):
# # 		conditions.append("party in %(party)s")

# # 	if not (
# # 		filters.get("account")
# # 		or filters.get("party")
# # 		or filters.get("group_by") in ["Group by Account", "Group by Party"]
# # 	):
# # 		conditions.append("posting_date >=%(from_date)s")

# # 	conditions.append("(posting_date <=%(to_date)s or is_opening = 'Yes')")

# # 	if filters.get("project"):
# # 		conditions.append("project in %(project)s")

# # 	if filters.get("finance_book"):
# # 		if filters.get("include_default_book_entries"):
# # 			conditions.append(
# # 				"(finance_book in (%(finance_book)s, %(company_fb)s, '') OR finance_book IS NULL)"
# # 			)
# # 		else:
# # 			conditions.append("finance_book in (%(finance_book)s)")

# # 	if not filters.get("show_cancelled_entries"):
# # 		conditions.append("is_cancelled = 0")

# # 	from frappe.desk.reportview import build_match_conditions

# # 	match_conditions = build_match_conditions("GL Entry")

# # 	if match_conditions:
# # 		conditions.append(match_conditions)

# # 	if filters.get("include_dimensions"):
# # 		accounting_dimensions = get_accounting_dimensions(as_list=False)

# # 		if accounting_dimensions:
# # 			for dimension in accounting_dimensions:
# # 				if not dimension.disabled:
# # 					if filters.get(dimension.fieldname):
# # 						if frappe.get_cached_value("DocType", dimension.document_type, "is_tree"):
# # 							filters[dimension.fieldname] = get_dimension_with_children(
# # 								dimension.document_type, filters.get(dimension.fieldname)
# # 							)
# # 							conditions.append("{0} in %({0})s".format(dimension.fieldname))
# # 						else:
# # 							conditions.append("{0} in (%({0})s)".format(dimension.fieldname))

# # 	return "and {}".format(" and ".join(conditions)) if conditions else ""

# # def new_conditions(filters):
# # 	conditions = []

# # 	if filters.get("account"):
# # 		filters.account = get_accounts_with_children(filters.account)
# # 		conditions.append("gl.account in %(account)s")

# # 	if filters.get("cost_center"):
# # 		filters.cost_center = get_cost_centers_with_children(filters.cost_center)
# # 		conditions.append("gl.cost_center in %(cost_center)s")

# # 	if filters.get("voucher_no"):
# # 		conditions.append("gl.voucher_no=%(voucher_no)s")

# # 	if filters.get("group_by") == "Group by Party" and not filters.get("party_type"):
# # 		conditions.append("gl.party_type in ('Customer', 'Supplier')")

# # 	if filters.get("party_type"):
# # 		conditions.append("gl.party_type=%(party_type)s")

# # 	if filters.get("party"):
# # 		conditions.append("gl.party in %(party)s")

# # 	if not (
# # 		filters.get("account")
# # 		or filters.get("party")
# # 		or filters.get("group_by") in ["Group by Account", "Group by Party"]
# # 	):
# # 		conditions.append("gl.posting_date >=%(from_date)s")

# # 	conditions.append("(gl.posting_date <=%(to_date)s or gl.is_opening = 'Yes')")

# # 	if filters.get("project"):
# # 		conditions.append("gl.project in %(project)s")

# # 	if filters.get("finance_book"):
# # 		if filters.get("include_default_book_entries"):
# # 			conditions.append(
# # 				"(gl.finance_book in (%(finance_book)s, %(company_fb)s, '') OR finance_book IS NULL)"
# # 			)
# # 		else:
# # 			conditions.append("gl.finance_book in (%(finance_book)s)")

# # 	if not filters.get("show_cancelled_entries"):
# # 		conditions.append("gl.is_cancelled = 0")

# # 	from frappe.desk.reportview import build_match_conditions

# # 	match_conditions = build_match_conditions("GL Entry")

# # 	if match_conditions:
# # 		conditions.append(match_conditions)

# # 	if filters.get("include_dimensions"):
# # 		accounting_dimensions = get_accounting_dimensions(as_list=False)

# # 		if accounting_dimensions:
# # 			for dimension in accounting_dimensions:
# # 				if not dimension.disabled:
# # 					if filters.get(dimension.fieldname):
# # 						if frappe.get_cached_value("DocType", dimension.document_type, "is_tree"):
# # 							filters[dimension.fieldname] = get_dimension_with_children(
# # 								dimension.document_type, filters.get(dimension.fieldname)
# # 							)
# # 							conditions.append("{0} in %({0})s".format(dimension.fieldname))
# # 						else:
# # 							conditions.append("{0} in (%({0})s)".format(dimension.fieldname))

# # 	return "and {}".format(" and ".join(conditions)) if conditions else ""

# # def get_accounts_with_children(accounts):
# # 	if not isinstance(accounts, list):
# # 		accounts = [d.strip() for d in accounts.strip().split(",") if d]

# # 	all_accounts = []
# # 	for d in accounts:
# # 		if frappe.db.exists("Account", d):
# # 			lft, rgt = frappe.db.get_value("Account", d, ["lft", "rgt"])
# # 			children = frappe.get_all("Account", filters={"lft": [">=", lft], "rgt": ["<=", rgt]})
# # 			all_accounts += [c.name for c in children]
# # 		else:
# # 			frappe.throw(_("Account: {0} does not exist").format(d))

# # 	return list(set(all_accounts))


# # def get_data_with_opening_closing(filters, account_details, accounting_dimensions, gl_entries):
# # 	data = []

# # 	gle_map = initialize_gle_map(gl_entries, filters)

# # 	totals, entries = get_accountwise_gle(filters, accounting_dimensions, gl_entries, gle_map)

# # 	# Opening for filtered account
# # 	data.append(totals.opening)

# # 	if filters.get("group_by") != "Group by Voucher (Consolidated)":
# # 		for acc, acc_dict in iteritems(gle_map):
# # 			# acc
# # 			if acc_dict.entries:
# # 				# opening
# # 				data.append({})
# # 				if filters.get("group_by") != "Group by Voucher":
# # 					data.append(acc_dict.totals.opening)

# # 				data += acc_dict.entries

# # 				# totals
# # 				data.append(acc_dict.totals.total)

# # 				# closing
# # 				if filters.get("group_by") != "Group by Voucher":
# # 					data.append(acc_dict.totals.closing)
# # 		data.append({})
# # 	else:
# # 		data += entries

# # 	# totals
# # 	data.append(totals.total)

# # 	# closing
# # 	data.append(totals.closing)

# # 	return data


# # def get_totals_dict():
# # 	def _get_debit_credit_dict(label):
# # 		return _dict(
# # 			account="'{0}'".format(label),
# # 			debit=0.0,
# # 			credit=0.0,
# # 			debit_in_account_currency=0.0,
# # 			credit_in_account_currency=0.0,
# # 		)

# # 	return _dict(
# # 		opening=_get_debit_credit_dict(TRANSLATIONS.OPENING),
# # 		total=_get_debit_credit_dict(TRANSLATIONS.TOTAL),
# # 		closing=_get_debit_credit_dict(TRANSLATIONS.CLOSING_TOTAL),
# # 	)


# # def group_by_field(group_by):
# # 	if group_by == "Group by Party":
# # 		return "party"
# # 	elif group_by in ["Group by Voucher (Consolidated)", "Group by Account"]:
# # 		return "account"
# # 	else:
# # 		return "voucher_no"


# # def initialize_gle_map(gl_entries, filters):
# # 	gle_map = OrderedDict()
# # 	group_by = group_by_field(filters.get("group_by"))

# # 	for gle in gl_entries:
# # 		gle_map.setdefault(gle.get(group_by), _dict(totals=get_totals_dict(), entries=[]))
# # 	return gle_map


# # def get_accountwise_gle(filters, accounting_dimensions, gl_entries, gle_map):
# # 	totals = get_totals_dict()
# # 	entries = []
# # 	consolidated_gle = OrderedDict()
# # 	group_by = group_by_field(filters.get("group_by"))
# # 	group_by_voucher_consolidated = filters.get("group_by") == "Group by Voucher (Consolidated)"

# # 	if filters.get("show_net_values_in_party_account"):
# # 		account_type_map = get_account_type_map(filters.get("company"))

# # 	def update_value_in_dict(data, key, gle):
# # 		data[key].debit += gle.debit
# # 		data[key].credit += gle.credit

# # 		data[key].debit_in_account_currency += gle.debit_in_account_currency
# # 		data[key].credit_in_account_currency += gle.credit_in_account_currency

# # 		if filters.get("show_net_values_in_party_account") and account_type_map.get(
# # 			data[key].account
# # 		) in ("Receivable", "Payable"):
# # 			net_value = data[key].debit - data[key].credit
# # 			net_value_in_account_currency = (
# # 				data[key].debit_in_account_currency - data[key].credit_in_account_currency
# # 			)

# # 			if net_value < 0:
# # 				dr_or_cr = "credit"
# # 				rev_dr_or_cr = "debit"
# # 			else:
# # 				dr_or_cr = "debit"
# # 				rev_dr_or_cr = "credit"

# # 			data[key][dr_or_cr] = abs(net_value)
# # 			data[key][dr_or_cr + "_in_account_currency"] = abs(net_value_in_account_currency)
# # 			data[key][rev_dr_or_cr] = 0
# # 			data[key][rev_dr_or_cr + "_in_account_currency"] = 0

# # 		if data[key].against_voucher and gle.against_voucher:
# # 			data[key].against_voucher += ", " + gle.against_voucher

# # 	from_date, to_date = getdate(filters.from_date), getdate(filters.to_date)
# # 	show_opening_entries = filters.get("show_opening_entries")

# # 	for gle in gl_entries:
# # 		group_by_value = gle.get(group_by)

# # 		if gle.posting_date < from_date or (cstr(gle.is_opening) == "Yes" and not show_opening_entries):
# # 			if not group_by_voucher_consolidated:
# # 				update_value_in_dict(gle_map[group_by_value].totals, "opening", gle)
# # 				update_value_in_dict(gle_map[group_by_value].totals, "closing", gle)

# # 			update_value_in_dict(totals, "opening", gle)
# # 			update_value_in_dict(totals, "closing", gle)

# # 		elif gle.posting_date <= to_date:
# # 			if not group_by_voucher_consolidated:
# # 				update_value_in_dict(gle_map[group_by_value].totals, "total", gle)
# # 				update_value_in_dict(gle_map[group_by_value].totals, "closing", gle)
# # 				update_value_in_dict(totals, "total", gle)
# # 				update_value_in_dict(totals, "closing", gle)

# # 				gle_map[group_by_value].entries.append(gle)

# # 			elif group_by_voucher_consolidated:
# # 				keylist = [
# # 					gle.get("voucher_type"),
# # 					gle.get("voucher_no"),
# # 					gle.get("account"),
# # 					gle.get("party_type"),
# # 					gle.get("party"),
# # 				]
# # 				if filters.get("include_dimensions"):
# # 					for dim in accounting_dimensions:
# # 						keylist.append(gle.get(dim))
# # 					keylist.append(gle.get("cost_center"))

# # 				key = tuple(keylist)
# # 				if key not in consolidated_gle:
# # 					consolidated_gle.setdefault(key, gle)
# # 				else:
# # 					update_value_in_dict(consolidated_gle, key, gle)

# # 	for key, value in consolidated_gle.items():
# # 		update_value_in_dict(totals, "total", value)
# # 		update_value_in_dict(totals, "closing", value)
# # 		entries.append(value)

# # 	return totals, entries


# # def get_account_type_map(company):
# # 	account_type_map = frappe._dict(
# # 		frappe.get_all(
# # 			"Account", fields=["name", "account_type"], filters={"company": company}, as_list=1
# # 		)
# # 	)

# # 	return account_type_map


# # def get_result_as_list(data, filters):
# # 	balance, balance_in_account_currency = 0, 0
# # 	inv_details = get_supplier_invoice_details()

# # 	for d in data:
# # 		if not d.get("posting_date"):
# # 			balance, balance_in_account_currency = 0, 0

# # 		balance = get_balance(d, balance, "debit", "credit")
# # 		d["balance"] = balance

# # 		d["account_currency"] = filters.account_currency
# # 		d["bill_no"] = inv_details.get(d.get("against_voucher"), "")

# # 	return data


# # def get_supplier_invoice_details():
# # 	inv_details = {}
# # 	for d in frappe.db.sql(
# # 		""" select name, bill_no from `tabPurchase Invoice`
# # 		where docstatus = 1 and bill_no is not null and bill_no != '' """,
# # 		as_dict=1,
# # 	):
# # 		inv_details[d.name] = d.bill_no

# # 	return inv_details


# # def get_balance(row, balance, debit_field, credit_field):
# # 	balance += row.get(debit_field, 0) - row.get(credit_field, 0)

# # 	return balance


# # def get_columns(filters):
# # 	if filters.get("presentation_currency"):
# # 		currency = filters["presentation_currency"]
# # 	else:
# # 		if filters.get("company"):
# # 			currency = get_company_currency(filters["company"])
# # 		else:
# # 			company = get_default_company()
# # 			currency = get_company_currency(company)

# # 	columns = [
# # 		{
# # 			"label": _("GL Entry"),
# # 			"fieldname": "gl_entry",
# # 			"fieldtype": "Link",
# # 			"options": "GL Entry",
# # 			"hidden": 1,
# # 		},
# # 		{"label": _("Posting Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 90},
# # 		{
# # 			"label": _("Account"),
# # 			"fieldname": "account",
# # 			"fieldtype": "Link",
# # 			"options": "Account",
# # 			"width": 180,
# # 		},
# # 		{
# # 			"label": _("Debit ({0})").format(currency),
# # 			"fieldname": "debit",
# # 			"fieldtype": "Float",
# # 			"width": 100,
# # 		},
# # 		{
# # 			"label": _("Credit ({0})").format(currency),
# # 			"fieldname": "credit",
# # 			"fieldtype": "Float",
# # 			"width": 100,
# # 		},
# # 		{
# # 			"label": _("Balance ({0})").format(currency),
# # 			"fieldname": "balance",
# # 			"fieldtype": "Float",
# # 			"width": 130,
# # 		},
# # 	]

# # 	columns.extend(
# # 		[
# # 			{"label": _("Voucher Type"), "fieldname": "voucher_type", "width": 120},
# # 			{
# # 				"label": _("Voucher No"),
# # 				"fieldname": "voucher_no",
# # 				"fieldtype": "Dynamic Link",
# # 				"options": "voucher_type",
# # 				"width": 180,
# # 			},
# # 			{
# # 				"label": _("Item Name"),
# # 				"fieldname": "item_name",
# # 				"fieldtype": "Data",
# # 				# "options": "voucher_type",
# # 				"width": 80,
# # 			},
# # 			{
# # 				"label": _("Item Type"),
# # 				"fieldname": "item_type",
# # 				"fieldtype": "Data",
# # 				# "options": "voucher_type",
# # 				"width": 80,
# # 			},
# # 			{
# # 				"label": _("Item Qty"),
# # 				"fieldname": "item_qty",
# # 				"fieldtype": "Float",
# # 				# "options": "voucher_type",
# # 				"width": 80,
# # 			},
# # 			{
# # 				"label": _("Item Rate"),
# # 				"fieldname": "item_rate",
# # 				"fieldtype": "Currency",
# # 				# "options": "voucher_type",
# # 				"width": 80,
# # 			},
# # 			{
# # 				"label": _("Cheque No"),
# # 				"fieldname": "journal_entry_cheque_no",
# # 				"fieldtype": "Data",
# # 				# "options": "voucher_type",
# # 				"width": 80,
# # 			},
# # 			{
# # 				"label": _("Cheque Date"),
# # 				"fieldname": "journal_entry_cheque_date",
# # 				"fieldtype": "Date",
# # 				# "options": "voucher_type",
# # 				"width": 80,
# # 			},
# # 			{"label": _("Against Account"), "fieldname": "against", "width": 120},
# # 			{"label": _("Party Type"), "fieldname": "party_type", "width": 100},
# # 			{"label": _("Party"), "fieldname": "party", "width": 100},
# # 			{"label": _("Project"), "options": "Project", "fieldname": "project", "width": 100},
# # 		]
# # 	)

# # 	if filters.get("include_dimensions"):
# # 		for dim in get_accounting_dimensions(as_list=False):
# # 			columns.append(
# # 				{"label": _(dim.label), "options": dim.label, "fieldname": dim.fieldname, "width": 100}
# # 			)
# # 		columns.append(
# # 			{"label": _("Cost Center"), "options": "Cost Center", "fieldname": "cost_center", "width": 100}
# # 		)

# # 	columns.extend(
# # 		[
# # 			{"label": _("Against Voucher Type"), "fieldname": "against_voucher_type", "width": 100},
# # 			{
# # 				"label": _("Against Voucher"),
# # 				"fieldname": "against_voucher",
# # 				"fieldtype": "Dynamic Link",
# # 				"options": "against_voucher_type",
# # 				"width": 100,
# # 			},
# # 			{"label": _("Supplier Invoice No"), "fieldname": "bill_no", "fieldtype": "Data", "width": 100},
# # 			{"label": _("Remarks"), "fieldname": "remarks", "width": 400},
# # 		]
# # 	)

# # 	return columns




# # # # import frappe


# # # # Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
# # # # License: GNU General Public License v3. See license.txt


# # # from collections import OrderedDict

# # # import frappe
# # # from frappe import _, _dict
# # # from frappe.utils import cstr, getdate
# # # from six import iteritems

# # # from erpnext import get_company_currency, get_default_company
# # # from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import (
# # # 	get_accounting_dimensions,
# # # 	get_dimension_with_children,
# # # )
# # # from erpnext.accounts.report.financial_statements import get_cost_centers_with_children
# # # from erpnext.accounts.report.utils import convert_to_presentation_currency, get_currency
# # # from erpnext.accounts.utils import get_account_currency

# # # # to cache translations
# # # TRANSLATIONS = frappe._dict()


# # # def execute(filters=None):
# # # 	if not filters:
# # # 		return [], []

# # # 	account_details = {}

# # # 	if filters and filters.get("print_in_account_currency") and not filters.get("account"):
# # # 		frappe.throw(_("Select an account to print in account currency"))

# # # 	for acc in frappe.db.sql("""select name, is_group from tabAccount""", as_dict=1):
# # # 		account_details.setdefault(acc.name, acc)

# # # 	if filters.get("party"):
# # # 		filters.party = frappe.parse_json(filters.get("party"))

# # # 	validate_filters(filters, account_details)

# # # 	validate_party(filters)

# # # 	filters = set_account_currency(filters)

# # # 	columns = get_columns(filters)

# # # 	update_translations()

# # # 	res = get_result(filters, account_details)

# # # 	return columns, res


# # # def update_translations():
# # # 	TRANSLATIONS.update(
# # # 		dict(OPENING=_("Opening"), TOTAL=_("Total"), CLOSING_TOTAL=_("Closing (Opening + Total)"))
# # # 	)


# # # def validate_filters(filters, account_details):
# # # 	if not filters.get("company"):
# # # 		frappe.throw(_("{0} is mandatory").format(_("Company")))

# # # 	if not filters.get("from_date") and not filters.get("to_date"):
# # # 		frappe.throw(
# # # 			_("{0} and {1} are mandatory").format(frappe.bold(_("From Date")), frappe.bold(_("To Date")))
# # # 		)

# # # 	if filters.get("account"):
# # # 		filters.account = frappe.parse_json(filters.get("account"))
# # # 		for account in filters.account:
# # # 			if not account_details.get(account):
# # # 				frappe.throw(_("Account {0} does not exists").format(account))

# # # 	if filters.get("account") and filters.get("group_by") == "Group by Account":
# # # 		filters.account = frappe.parse_json(filters.get("account"))
# # # 		for account in filters.account:
# # # 			if account_details[account].is_group == 0:
# # # 				frappe.throw(_("Can not filter based on Child Account, if grouped by Account"))

# # # 	if filters.get("voucher_no") and filters.get("group_by") in ["Group by Voucher"]:
# # # 		frappe.throw(_("Can not filter based on Voucher No, if grouped by Voucher"))

# # # 	if filters.from_date > filters.to_date:
# # # 		frappe.throw(_("From Date must be before To Date"))

# # # 	if filters.get("project"):
# # # 		filters.project = frappe.parse_json(filters.get("project"))

# # # 	if filters.get("cost_center"):
# # # 		filters.cost_center = frappe.parse_json(filters.get("cost_center"))


# # # def validate_party(filters):
# # # 	party_type, party = filters.get("party_type"), filters.get("party")

# # # 	if party and party_type:
# # # 		for d in party:
# # # 			if not frappe.db.exists(party_type, d):
# # # 				frappe.throw(_("Invalid {0}: {1}").format(party_type, d))


# # # def set_account_currency(filters):
# # # 	if filters.get("account") or (filters.get("party") and len(filters.party) == 1):
# # # 		filters["company_currency"] = frappe.get_cached_value(
# # # 			"Company", filters.company, "default_currency"
# # # 		)
# # # 		account_currency = None

# # # 		if filters.get("account"):
# # # 			if len(filters.get("account")) == 1:
# # # 				account_currency = get_account_currency(filters.account[0])
# # # 			else:
# # # 				currency = get_account_currency(filters.account[0])
# # # 				is_same_account_currency = True
# # # 				for account in filters.get("account"):
# # # 					if get_account_currency(account) != currency:
# # # 						is_same_account_currency = False
# # # 						break

# # # 				if is_same_account_currency:
# # # 					account_currency = currency

# # # 		elif filters.get("party"):
# # # 			gle_currency = frappe.db.get_value(
# # # 				"GL Entry",
# # # 				{"party_type": filters.party_type, "party": filters.party[0], "company": filters.company},
# # # 				"account_currency",
# # # 			)

# # # 			if gle_currency:
# # # 				account_currency = gle_currency
# # # 			else:
# # # 				account_currency = (
# # # 					None
# # # 					if filters.party_type in ["Employee", "Student", "Shareholder", "Member"]
# # # 					else frappe.db.get_value(filters.party_type, filters.party[0], "default_currency")
# # # 				)

# # # 		filters["account_currency"] = account_currency or filters.company_currency
# # # 		if filters.account_currency != filters.company_currency and not filters.presentation_currency:
# # # 			filters.presentation_currency = filters.account_currency

# # # 	return filters


# # # def get_result(filters, account_details):
# # # 	accounting_dimensions = []
# # # 	if filters.get("include_dimensions"):
# # # 		accounting_dimensions = get_accounting_dimensions()

# # # 	gl_entries = get_gl_entries(filters, accounting_dimensions, filters.get("voucher"))

# # # 	data = get_data_with_opening_closing(filters, account_details, accounting_dimensions, gl_entries)

# # # 	result = get_result_as_list(data, filters)

# # # 	return result







# # # def get_gl_entries(filters, accounting_dimensions, voucher_filter=None):
# # #     currency_map = get_currency(filters)
# # #     select_fields = """, debit, credit, debit_in_account_currency,
# # #         credit_in_account_currency """

# # #     order_by_statement = "order by posting_date, account, creation"

# # #     if filters.get("include_dimensions"):
# # #         order_by_statement = "order by posting_date, creation"

# # #     voucher_condition = f"AND gl.voucher_type = '{voucher_filter}'" if voucher_filter else ""

# # #     if filters.get("group_by") == "Group by Voucher":
# # #         order_by_statement = "order by posting_date, voucher_type, voucher_no"
# # #     if filters.get("group_by") == "Group by Account":
# # #         order_by_statement = "order by account, posting_date, creation"

# # #     if filters.get("include_default_book_entries"):
# # #         filters["company_fb"] = frappe.db.get_value(
# # #             "Company", filters.get("company"), "default_finance_book"
# # #         )

# # #     dimension_fields = ""
# # #     if accounting_dimensions:
# # #         dimension_fields = ", ".join(accounting_dimensions) + ","

# # #     distributed_cost_center_query = ""
# # #     if filters and filters.get("cost_center"):
# # #         select_fields_with_percentage = """, debit*(DCC_allocation.percentage_allocation/100) as debit,
# # #         credit*(DCC_allocation.percentage_allocation/100) as credit,
# # #         debit_in_account_currency*(DCC_allocation.percentage_allocation/100) as debit_in_account_currency,
# # #         credit_in_account_currency*(DCC_allocation.percentage_allocation/100) as credit_in_account_currency """

# # #         distributed_cost_center_query = """
# # #         UNION ALL
# # #         SELECT name as gl_entry,
# # #             gl.posting_date,
# # #             gl.account,
# # #             gl.party_type,
# # #             gl.party,
# # #             gl.voucher_type,
# # #             gl.voucher_no, {dimension_fields}
# # #             gl.cost_center, gl.project,
# # #             gl.against_voucher_type,
# # #             gl.against_voucher,
# # #             gl.account_currency,
# # #             gl.remarks, gl.against,
# # #             gl.is_opening, `tabGL Entry`.creation gl {select_fields_with_percentage}
# # #         FROM `tabGL Entry`,
# # #         (
# # #             SELECT parent, sum(percentage_allocation) as percentage_allocation
# # #             FROM `tabDistributed Cost Center`
# # #             WHERE cost_center IN %(cost_center)s
# # #             AND parent NOT IN %(cost_center)s
# # #             GROUP BY parent
# # #         ) as DCC_allocation
# # #         WHERE company=%(company)s
# # #         {conditions}
# # #         AND posting_date <= %(to_date)s
# # #         AND cost_center = DCC_allocation.parent
# # #         """.format(
# # #             dimension_fields=dimension_fields,
# # #             select_fields_with_percentage=select_fields_with_percentage,
# # #             conditions=get_conditions(filters).replace("and cost_center in %(cost_center)s ", ""),
# # #         )


# # #     if filters.get("voucher") == "All":
# # #         gl_entries = frappe.db.sql(
# # #             """
# # #             select
# # #                 gl.name as gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # #                 gl.voucher_type, gl.voucher_no, {dimension_fields}
# # #                 gl.cost_center, gl.project,
# # #                 gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # #                 gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # #                 si.name as sales_invoice_name,
# # #     			sii.qty as item_qty,
# # #     			sii.item_name as item_name,
# # #     			sii.rate as item_rate,
# # #     			sii.amount as item_amount,
# # # 				sii.item_type as item_type
# # #             from `tabGL Entry` gl
# # #             LEFT JOIN
# # #     			`tabSales Invoice` si ON gl.voucher_no = si.name AND gl.voucher_type = 'Sales Invoice' AND gl.account = 'Debtors - SL'
# # # 			LEFT JOIN
# # #     			`tabSales Invoice Item` sii ON sii.parent = si.name
# # # 			WHERE
# # #     			(gl.voucher_type = 'Sales Invoice' AND gl.account = 'Debtors - SL')
# # #     			OR
# # #     			(gl.voucher_type = 'Journal Entry' AND gl.account = 'Debtors - SL') AND gl.company=%(company)s
            
# # #             {distributed_cost_center_query}
# # #             {order_by_statement}
# # #             """.format(
# # #                 dimension_fields=dimension_fields,
# # #                 select_fields=select_fields,
# # #                 conditions=get_conditions(filters),
# # #                 distributed_cost_center_query=distributed_cost_center_query,
# # #                 order_by_statement=order_by_statement,
# # #                 voucher_condition=voucher_condition,
# # #             ),
# # #             filters,
# # #             as_dict=1,
# # #         )
# # #     elif filters.get("voucher") == "Journal Entry":
# # #         gl_entries = frappe.db.sql(
# # #             """
# # #             select
# # #                 gl.name AS gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # #                 gl.voucher_type, gl.voucher_no, {dimension_fields}
# # #                 gl.cost_center, gl.project,
# # #                 gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # #                 gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields}	
# # #             FROM `tabGL Entry` gl
# # #             WHERE gl.voucher_type = "Journal Entry" AND gl.account = "Debtors - SL" AND gl.company=%(company)s 
# # #             {distributed_cost_center_query}
# # #             {order_by_statement}
# # #             """.format(
# # #                 dimension_fields=dimension_fields,
# # #                 select_fields=select_fields,
# # #                 conditions=get_conditions(filters),
# # #                 distributed_cost_center_query=distributed_cost_center_query,
# # #                 order_by_statement=order_by_statement,
# # #             ),
# # #             filters,
# # #             as_dict=1,
# # #         )
# # #     elif filters.get("voucher") == "Sales Invoice":
# # #         gl_entries = frappe.db.sql(
# # #             """
# # #             select
# # #                 gl.name as gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # #                 gl.voucher_type, gl.voucher_no, {dimension_fields}
# # #                 gl.cost_center, gl.project,
# # #                 gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # #                 gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # #                 sii.qty as item_qty, sii.item_type as item_type, sii.item_name as item_name, sii.rate as item_rate, sii.amount as item_amount
# # #             from `tabGL Entry` gl
# # #             left join `tabSales Invoice` si on si.name = gl.voucher_no
# # #             left join `tabSales Invoice Item` sii on sii.parent = si.name
# # #             where gl.voucher_type = "Sales Invoice" AND gl.account = "Debtors - SL" AND gl.company=%(company)s
# # #             {voucher_condition}
# # #             {distributed_cost_center_query}
# # #             {order_by_statement}
# # #             """.format(
# # #                 dimension_fields=dimension_fields,
# # #                 select_fields=select_fields,
# # #                 conditions=get_conditions(filters),
# # #                 distributed_cost_center_query=distributed_cost_center_query,
# # #                 order_by_statement=order_by_statement,
# # #                 voucher_condition=voucher_condition,
# # #             ),
# # #             filters,
# # #             as_dict=1,
# # #         )	
# # #     else:
# # #         # Handle other voucher types or raise an exception if needed
# # #         raise frappe.ValidationError(_("Invalid voucher type specified"))

# # #     if filters.get("presentation_currency"):
# # #         return convert_to_presentation_currency(gl_entries, currency_map, filters.get("company"))
# # #     else:
# # #         return gl_entries




# # # # def get_gl_entries(filters, accounting_dimensions, voucher_filter=None):
# # # #     currency_map = get_currency(filters)
# # # #     select_fields = """, debit, credit, debit_in_account_currency,
# # # #         credit_in_account_currency """

# # # #     order_by_statement = "order by posting_date, account, creation"

# # # #     if filters.get("include_dimensions"):
# # # #         order_by_statement = "order by posting_date, creation"

# # # #     voucher_condition = f"AND gl.voucher_type = '{voucher_filter}'" if voucher_filter else ""

# # # #     if filters.get("group_by") == "Group by Voucher":
# # # #         order_by_statement = "order by posting_date, voucher_type, voucher_no"
# # # #     if filters.get("group_by") == "Group by Account":
# # # #         order_by_statement = "order by account, posting_date, creation"

# # # #     if filters.get("include_default_book_entries"):
# # # #         filters["company_fb"] = frappe.db.get_value(
# # # #             "Company", filters.get("company"), "default_finance_book"
# # # #         )

# # # #     dimension_fields = ""
# # # #     if accounting_dimensions:
# # # #         dimension_fields = ", ".join(accounting_dimensions) + ","

# # # #     distributed_cost_center_query = ""
# # # #     if filters and filters.get("cost_center"):
# # # #         select_fields_with_percentage = """, debit*(DCC_allocation.percentage_allocation/100) as debit,
# # # #         credit*(DCC_allocation.percentage_allocation/100) as credit,
# # # #         debit_in_account_currency*(DCC_allocation.percentage_allocation/100) as debit_in_account_currency,
# # # #         credit_in_account_currency*(DCC_allocation.percentage_allocation/100) as credit_in_account_currency """

# # # #         distributed_cost_center_query = """
# # # #         UNION ALL
# # # #         SELECT name as gl_entry,
# # # #             gl.posting_date,
# # # #             gl.account,
# # # #             gl.party_type,
# # # #             gl.party,
# # # #             gl.voucher_type,
# # # #             gl.voucher_no, {dimension_fields}
# # # #             gl.cost_center, gl.project,
# # # #             gl.against_voucher_type,
# # # #             gl.against_voucher,
# # # #             gl.account_currency,
# # # #             gl.remarks, gl.against,
# # # #             gl.is_opening, `tabGL Entry`.creation gl {select_fields_with_percentage}
# # # #         FROM `tabGL Entry`,
# # # #         (
# # # #             SELECT parent, sum(percentage_allocation) as percentage_allocation
# # # #             FROM `tabDistributed Cost Center`
# # # #             WHERE cost_center IN %(cost_center)s
# # # #             AND parent NOT IN %(cost_center)s
# # # #             GROUP BY parent
# # # #         ) as DCC_allocation
# # # #         WHERE company=%(company)s
# # # #         {conditions}
# # # #         AND posting_date <= %(to_date)s
# # # #         AND cost_center = DCC_allocation.parent
# # # #         """.format(
# # # #             dimension_fields=dimension_fields,
# # # #             select_fields_with_percentage=select_fields_with_percentage,
# # # #             conditions=get_conditions(filters).replace("and cost_center in %(cost_center)s ", ""),
# # # #         )


# # # #     if filters.get("voucher") == "Sales Invoice":
# # # #         gl_entries = frappe.db.sql(
# # # #             """
# # # #             select
# # # #                 gl.name as gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # # #                 gl.voucher_type, gl.voucher_no, {dimension_fields}
# # # #                 gl.cost_center, gl.project,
# # # #                 gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # # #                 gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # # #                 sii.qty as item_qty, sii.item_name as item_name, sii.rate as item_rate, sii.amount as item_amount
# # # #             from `tabGL Entry` gl
# # # #             left join `tabSales Invoice` si on si.name = gl.voucher_no
# # # #             left join `tabSales Invoice Item` sii on sii.parent = si.name
# # # #             where gl.voucher_type = "Sales Invoice" AND gl.account = "1310 - Debtors - TC" AND gl.company=%(company)s
# # # #             {voucher_condition}
# # # #             {distributed_cost_center_query}
# # # #             {order_by_statement}
# # # #             """.format(
# # # #                 dimension_fields=dimension_fields,
# # # #                 select_fields=select_fields,
# # # #                 conditions=get_conditions(filters),
# # # #                 distributed_cost_center_query=distributed_cost_center_query,
# # # #                 order_by_statement=order_by_statement,
# # # #                 voucher_condition=voucher_condition,
# # # #             ),
# # # #             filters,
# # # #             as_dict=1,
# # # #         )
# # # #     elif filters.get("voucher") == "Journal Entry":
# # # #         gl_entries = frappe.db.sql(
# # # #             """
# # # #             select
# # # #                 gl.name AS gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # # #                 gl.voucher_type, gl.voucher_no, {dimension_fields}
# # # #                 gl.cost_center, gl.project,
# # # #                 gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # # #                 gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # # #                 NULL AS item_qty, NULL AS item_name, NULL AS item_type, NULL AS item_rate, NULL AS item_amount
# # # #             FROM `tabGL Entry` gl
# # # #             WHERE gl.voucher_type = "Journal Entry" AND gl.company=%(company)s 
# # # #             {distributed_cost_center_query}
# # # #             {order_by_statement}
# # # #             """.format(
# # # #                 dimension_fields=dimension_fields,
# # # #                 select_fields=select_fields,
# # # #                 conditions=get_conditions(filters),
# # # #                 distributed_cost_center_query=distributed_cost_center_query,
# # # #                 order_by_statement=order_by_statement,
# # # #             ),
# # # #             filters,
# # # #             as_dict=1,
# # # #         )
# # # # 	elif filters.get("voucher") == "All":
# # # # 		gl_entries = frappe.db.sql(
# # # # 			"""
# # # # 			SELECT
# # # # 				gl.name AS gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # # # 				gl.voucher_type, gl.voucher_no, {dimension_fields}
# # # # 				gl.cost_center, gl.project,
# # # # 				gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # # # 				gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # # # 				sii.qty AS item_qty, sii.item_name AS item_name, sii.item_type AS item_type, sii.rate AS item_rate, sii.amount AS item_amount
# # # # 			FROM `tabGL Entry` gl
# # # # 			LEFT JOIN `tabSales Invoice` si ON si.name = gl.voucher_no
# # # # 			LEFT JOIN `tabSales Invoice Item` sii ON sii.parent = si.name
# # # # 			WHERE (gl.voucher_type = "Sales Invoice" OR gl.voucher_type = "Journal Entry") AND gl.company=%(company)s 
# # # # 			{voucher_condition}
# # # # 			{distributed_cost_center_query}
# # # # 			{order_by_statement}

# # # # 			UNION

# # # # 			SELECT
# # # # 				gl.name AS gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # # # 				gl.voucher_type, gl.voucher_no, {dimension_fields}
# # # # 				gl.cost_center, gl.project,
# # # # 				gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # # # 				gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # # # 				NULL AS item_qty, NULL AS item_name, NULL AS item_type, NULL AS item_rate, NULL AS item_amount
# # # # 			FROM `tabGL Entry` gl
# # # # 			WHERE (gl.voucher_type = "Sales Invoice" OR gl.voucher_type = "Journal Entry") AND gl.company=%(company)s 
# # # # 			{distributed_cost_center_query}
# # # # 			{order_by_statement}
# # # # 			""".format(
# # # # 				dimension_fields=dimension_fields,
# # # # 				select_fields=select_fields,
# # # # 				conditions=get_conditions(filters),
# # # # 				voucher_condition=voucher_condition,
# # # # 				distributed_cost_center_query=distributed_cost_center_query,
# # # # 				order_by_statement=order_by_statement,
# # # # 			),
# # # # 			filters,
# # # # 			as_dict=1,
# # # #     	)	
# # # #     else:
# # # #         # Handle other voucher types or raise an exception if needed
# # # #         raise frappe.ValidationError(_("Invalid voucher type specified"))

# # # #     if filters.get("presentation_currency"):
# # # #         return convert_to_presentation_currency(gl_entries, currency_map, filters.get("company"))
# # # #     else:
# # # #         return gl_entries




# # # # def get_gl_entries(filters, accounting_dimensions, voucher_filter=None):
# # # # 	currency_map = get_currency(filters)
# # # # 	select_fields = """, debit, credit, debit_in_account_currency,
# # # # 		credit_in_account_currency """

# # # # 	order_by_statement = "order by posting_date, account, creation"

# # # # 	if filters.get("include_dimensions"):
# # # # 		order_by_statement = "order by posting_date, creation"

# # # # 	voucher_condition = f"AND gl.voucher_type = '{voucher_filter}'" if voucher_filter else ""	

# # # # 	if filters.get("group_by") == "Group by Voucher":
# # # # 		order_by_statement = "order by posting_date, voucher_type, voucher_no"
# # # # 	if filters.get("group_by") == "Group by Account":
# # # # 		order_by_statement = "order by account, posting_date, creation"

# # # # 	if filters.get("include_default_book_entries"):
# # # # 		filters["company_fb"] = frappe.db.get_value(
# # # # 			"Company", filters.get("company"), "default_finance_book"
# # # # 		)

# # # # 	dimension_fields = ""
# # # # 	if accounting_dimensions:
# # # # 		dimension_fields = ", ".join(accounting_dimensions) + ","

# # # # 	distributed_cost_center_query = ""
# # # # 	if filters and filters.get("cost_center"):
# # # # 		select_fields_with_percentage = """, debit*(DCC_allocation.percentage_allocation/100) as debit,
# # # # 		credit*(DCC_allocation.percentage_allocation/100) as credit,
# # # # 		debit_in_account_currency*(DCC_allocation.percentage_allocation/100) as debit_in_account_currency,
# # # # 		credit_in_account_currency*(DCC_allocation.percentage_allocation/100) as credit_in_account_currency """

# # # # 		distributed_cost_center_query = """
# # # # 		UNION ALL
# # # # 		SELECT name as gl_entry,
# # # # 			gl.posting_date,
# # # # 			gl.account,
# # # # 			gl.party_type,
# # # # 			gl.party,
# # # # 			gl.voucher_type,
# # # # 			gl.voucher_no, {dimension_fields}
# # # # 			gl.cost_center, gl.project,
# # # # 			gl.against_voucher_type,
# # # # 			gl.against_voucher,
# # # # 			gl.account_currency,
# # # # 			gl.remarks, gl.against,
# # # # 			gl.is_opening, `tabGL Entry`.creation gl {select_fields_with_percentage}
# # # # 		FROM `tabGL Entry`,
# # # # 		(
# # # # 			SELECT parent, sum(percentage_allocation) as percentage_allocation
# # # # 			FROM `tabDistributed Cost Center`
# # # # 			WHERE cost_center IN %(cost_center)s
# # # # 			AND parent NOT IN %(cost_center)s
# # # # 			GROUP BY parent
# # # # 		) as DCC_allocation
# # # # 		WHERE company=%(company)s
# # # # 		{conditions}
# # # # 		AND posting_date <= %(to_date)s
# # # # 		AND cost_center = DCC_allocation.parent
# # # # 		""".format(
# # # # 			dimension_fields=dimension_fields,
# # # # 			select_fields_with_percentage=select_fields_with_percentage,
# # # # 			conditions=get_conditions(filters).replace("and cost_center in %(cost_center)s ", ""),
# # # # 		)
	

# # # # 	if filters.get("voucher") == "Sales Invoice":
# # # # 		gl_entries = frappe.db.sql(
# # # # 			"""
# # # # 			select
# # # # 				gl.name as gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # # # 				gl.voucher_type, gl.voucher_no, {dimension_fields}
# # # # 				gl.cost_center, gl.project,
# # # # 				gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # # # 				gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # # # 				sii.qty as item_qty, sii.item_name as item_name, sii.rate as item_rate, sii.amount as item_amount
# # # # 			from `tabGL Entry` gl
# # # # 			left join `tabSales Invoice` si on si.name = gl.voucher_no
# # # # 			left join `tabSales Invoice Item` sii on sii.parent = si.name
# # # # 			where gl.voucher_type = "Sales Invoice" AND gl.account = "1310 - Debtors - TC" AND gl.company=%(company)s 
# # # # 			{voucher_condition}
# # # # 			{distributed_cost_center_query}
# # # # 			{order_by_statement}
# # # # 			""".format(
# # # # 				dimension_fields=dimension_fields,
# # # # 				select_fields=select_fields,
# # # # 				conditions=get_conditions(filters),
# # # # 				distributed_cost_center_query=distributed_cost_center_query,
# # # # 				order_by_statement=order_by_statement,
# # # # 				voucher_condition=voucher_condition,
# # # # 			),
# # # # 			filters,
# # # # 			as_dict=1,
# # # # 		)
# # # # 	elif filters.get("voucher") == "Journal Entry":
# # # # 		gl_entries = frappe.db.sql(
# # # # 			"""
# # # # 			select
# # # # 				gl.name AS gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # # # 				gl.voucher_type, gl.voucher_no, {dimension_fields}
# # # # 				gl.cost_center, gl.project,
# # # # 				gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # # # 				gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # # # 				NULL AS item_qty, NULL AS item_name, NULL AS item_type, NULL AS item_rate, NULL AS item_amount
# # # # 			FROM `tabGL Entry` gl
# # # # 			WHERE gl.voucher_type = "Journal Entry" AND gl.company=%(company)s 
# # # # 			{distributed_cost_center_query}
# # # # 			{order_by_statement}
# # # # 			""".format(
# # # # 				dimension_fields=dimension_fields,
# # # # 				select_fields=select_fields,
# # # # 				conditions=get_conditions(filters),
# # # # 				distributed_cost_center_query=distributed_cost_center_query,
# # # # 				order_by_statement=order_by_statement,
# # # # 			),
# # # # 			filters,
# # # # 			as_dict=1,
# # # # 		)
# # # # 	else:
# # # #     # Handle other voucher types or raise an exception if needed
# # # #     raise frappe.ValidationError(_("Invalid voucher type specified"))

# # # # 	if filters.get("presentation_currency"):
# # # # 		return convert_to_presentation_currency(gl_entries, currency_map, filters.get("company"))
# # # # 	else:
# # # # 		return gl_entries


# # # def get_conditions(filters):
# # # 	conditions = []

# # # 	if filters.get("account"):
# # # 		filters.account = get_accounts_with_children(filters.account)
# # # 		conditions.append("account in %(account)s")

# # # 	if filters.get("cost_center"):
# # # 		filters.cost_center = get_cost_centers_with_children(filters.cost_center)
# # # 		conditions.append("cost_center in %(cost_center)s")

# # # 	if filters.get("voucher_no"):
# # # 		conditions.append("voucher_no=%(voucher_no)s")

# # # 	if filters.get("group_by") == "Group by Party" and not filters.get("party_type"):
# # # 		conditions.append("party_type in ('Customer', 'Supplier')")

# # # 	if filters.get("party_type"):
# # # 		conditions.append("party_type=%(party_type)s")

# # # 	if filters.get("party"):
# # # 		conditions.append("party in %(party)s")

# # # 	if not (
# # # 		filters.get("account")
# # # 		or filters.get("party")
# # # 		or filters.get("group_by") in ["Group by Account", "Group by Party"]
# # # 	):
# # # 		conditions.append("posting_date >=%(from_date)s")

# # # 	conditions.append("(posting_date <=%(to_date)s or is_opening = 'Yes')")

# # # 	if filters.get("project"):
# # # 		conditions.append("project in %(project)s")

# # # 	if filters.get("finance_book"):
# # # 		if filters.get("include_default_book_entries"):
# # # 			conditions.append(
# # # 				"(finance_book in (%(finance_book)s, %(company_fb)s, '') OR finance_book IS NULL)"
# # # 			)
# # # 		else:
# # # 			conditions.append("finance_book in (%(finance_book)s)")

# # # 	if not filters.get("show_cancelled_entries"):
# # # 		conditions.append("is_cancelled = 0")

# # # 	from frappe.desk.reportview import build_match_conditions

# # # 	match_conditions = build_match_conditions("GL Entry")

# # # 	if match_conditions:
# # # 		conditions.append(match_conditions)

# # # 	if filters.get("include_dimensions"):
# # # 		accounting_dimensions = get_accounting_dimensions(as_list=False)

# # # 		if accounting_dimensions:
# # # 			for dimension in accounting_dimensions:
# # # 				if not dimension.disabled:
# # # 					if filters.get(dimension.fieldname):
# # # 						if frappe.get_cached_value("DocType", dimension.document_type, "is_tree"):
# # # 							filters[dimension.fieldname] = get_dimension_with_children(
# # # 								dimension.document_type, filters.get(dimension.fieldname)
# # # 							)
# # # 							conditions.append("{0} in %({0})s".format(dimension.fieldname))
# # # 						else:
# # # 							conditions.append("{0} in (%({0})s)".format(dimension.fieldname))

# # # 	return "and {}".format(" and ".join(conditions)) if conditions else ""


# # # def get_accounts_with_children(accounts):
# # # 	if not isinstance(accounts, list):
# # # 		accounts = [d.strip() for d in accounts.strip().split(",") if d]

# # # 	all_accounts = []
# # # 	for d in accounts:
# # # 		if frappe.db.exists("Account", d):
# # # 			lft, rgt = frappe.db.get_value("Account", d, ["lft", "rgt"])
# # # 			children = frappe.get_all("Account", filters={"lft": [">=", lft], "rgt": ["<=", rgt]})
# # # 			all_accounts += [c.name for c in children]
# # # 		else:
# # # 			frappe.throw(_("Account: {0} does not exist").format(d))

# # # 	return list(set(all_accounts))


# # # def get_data_with_opening_closing(filters, account_details, accounting_dimensions, gl_entries):
# # # 	data = []

# # # 	gle_map = initialize_gle_map(gl_entries, filters)

# # # 	totals, entries = get_accountwise_gle(filters, accounting_dimensions, gl_entries, gle_map)

# # # 	# Opening for filtered account
# # # 	data.append(totals.opening)

# # # 	if filters.get("group_by") != "Group by Voucher (Consolidated)":
# # # 		for acc, acc_dict in iteritems(gle_map):
# # # 			# acc
# # # 			if acc_dict.entries:
# # # 				# opening
# # # 				data.append({})
# # # 				if filters.get("group_by") != "Group by Voucher":
# # # 					data.append(acc_dict.totals.opening)

# # # 				data += acc_dict.entries

# # # 				# totals
# # # 				data.append(acc_dict.totals.total)

# # # 				# closing
# # # 				if filters.get("group_by") != "Group by Voucher":
# # # 					data.append(acc_dict.totals.closing)
# # # 		data.append({})
# # # 	else:
# # # 		data += entries

# # # 	# totals
# # # 	data.append(totals.total)

# # # 	# closing
# # # 	data.append(totals.closing)

# # # 	return data


# # # def get_totals_dict():
# # # 	def _get_debit_credit_dict(label):
# # # 		return _dict(
# # # 			account="'{0}'".format(label),
# # # 			debit=0.0,
# # # 			credit=0.0,
# # # 			debit_in_account_currency=0.0,
# # # 			credit_in_account_currency=0.0,
# # # 		)

# # # 	return _dict(
# # # 		opening=_get_debit_credit_dict(TRANSLATIONS.OPENING),
# # # 		total=_get_debit_credit_dict(TRANSLATIONS.TOTAL),
# # # 		closing=_get_debit_credit_dict(TRANSLATIONS.CLOSING_TOTAL),
# # # 	)


# # # def group_by_field(group_by):
# # # 	if group_by == "Group by Party":
# # # 		return "party"
# # # 	elif group_by in ["Group by Voucher (Consolidated)", "Group by Account"]:
# # # 		return "account"
# # # 	else:
# # # 		return "voucher_no"


# # # def initialize_gle_map(gl_entries, filters):
# # # 	gle_map = OrderedDict()
# # # 	group_by = group_by_field(filters.get("group_by"))

# # # 	for gle in gl_entries:
# # # 		gle_map.setdefault(gle.get(group_by), _dict(totals=get_totals_dict(), entries=[]))
# # # 	return gle_map


# # # def get_accountwise_gle(filters, accounting_dimensions, gl_entries, gle_map):
# # # 	totals = get_totals_dict()
# # # 	entries = []
# # # 	consolidated_gle = OrderedDict()
# # # 	group_by = group_by_field(filters.get("group_by"))
# # # 	group_by_voucher_consolidated = filters.get("group_by") == "Group by Voucher (Consolidated)"

# # # 	if filters.get("show_net_values_in_party_account"):
# # # 		account_type_map = get_account_type_map(filters.get("company"))

# # # 	def update_value_in_dict(data, key, gle):
# # # 		data[key].debit += gle.debit
# # # 		data[key].credit += gle.credit

# # # 		data[key].debit_in_account_currency += gle.debit_in_account_currency
# # # 		data[key].credit_in_account_currency += gle.credit_in_account_currency

# # # 		if filters.get("show_net_values_in_party_account") and account_type_map.get(
# # # 			data[key].account
# # # 		) in ("Receivable", "Payable"):
# # # 			net_value = data[key].debit - data[key].credit
# # # 			net_value_in_account_currency = (
# # # 				data[key].debit_in_account_currency - data[key].credit_in_account_currency
# # # 			)

# # # 			if net_value < 0:
# # # 				dr_or_cr = "credit"
# # # 				rev_dr_or_cr = "debit"
# # # 			else:
# # # 				dr_or_cr = "debit"
# # # 				rev_dr_or_cr = "credit"

# # # 			data[key][dr_or_cr] = abs(net_value)
# # # 			data[key][dr_or_cr + "_in_account_currency"] = abs(net_value_in_account_currency)
# # # 			data[key][rev_dr_or_cr] = 0
# # # 			data[key][rev_dr_or_cr + "_in_account_currency"] = 0

# # # 		if data[key].against_voucher and gle.against_voucher:
# # # 			data[key].against_voucher += ", " + gle.against_voucher

# # # 	from_date, to_date = getdate(filters.from_date), getdate(filters.to_date)
# # # 	show_opening_entries = filters.get("show_opening_entries")

# # # 	for gle in gl_entries:
# # # 		group_by_value = gle.get(group_by)

# # # 		if gle.posting_date < from_date or (cstr(gle.is_opening) == "Yes" and not show_opening_entries):
# # # 			if not group_by_voucher_consolidated:
# # # 				update_value_in_dict(gle_map[group_by_value].totals, "opening", gle)
# # # 				update_value_in_dict(gle_map[group_by_value].totals, "closing", gle)

# # # 			update_value_in_dict(totals, "opening", gle)
# # # 			update_value_in_dict(totals, "closing", gle)

# # # 		elif gle.posting_date <= to_date:
# # # 			if not group_by_voucher_consolidated:
# # # 				update_value_in_dict(gle_map[group_by_value].totals, "total", gle)
# # # 				update_value_in_dict(gle_map[group_by_value].totals, "closing", gle)
# # # 				update_value_in_dict(totals, "total", gle)
# # # 				update_value_in_dict(totals, "closing", gle)

# # # 				gle_map[group_by_value].entries.append(gle)

# # # 			elif group_by_voucher_consolidated:
# # # 				keylist = [
# # # 					gle.get("voucher_type"),
# # # 					gle.get("voucher_no"),
# # # 					gle.get("account"),
# # # 					gle.get("party_type"),
# # # 					gle.get("party"),
# # # 				]
# # # 				if filters.get("include_dimensions"):
# # # 					for dim in accounting_dimensions:
# # # 						keylist.append(gle.get(dim))
# # # 					keylist.append(gle.get("cost_center"))

# # # 				key = tuple(keylist)
# # # 				if key not in consolidated_gle:
# # # 					consolidated_gle.setdefault(key, gle)
# # # 				else:
# # # 					update_value_in_dict(consolidated_gle, key, gle)

# # # 	for key, value in consolidated_gle.items():
# # # 		update_value_in_dict(totals, "total", value)
# # # 		update_value_in_dict(totals, "closing", value)
# # # 		entries.append(value)

# # # 	return totals, entries


# # # def get_account_type_map(company):
# # # 	account_type_map = frappe._dict(
# # # 		frappe.get_all(
# # # 			"Account", fields=["name", "account_type"], filters={"company": company}, as_list=1
# # # 		)
# # # 	)

# # # 	return account_type_map


# # # def get_result_as_list(data, filters):
# # # 	balance, balance_in_account_currency = 0, 0
# # # 	inv_details = get_supplier_invoice_details()

# # # 	for d in data:
# # # 		if not d.get("posting_date"):
# # # 			balance, balance_in_account_currency = 0, 0

# # # 		balance = get_balance(d, balance, "debit", "credit")
# # # 		d["balance"] = balance

# # # 		d["account_currency"] = filters.account_currency
# # # 		d["bill_no"] = inv_details.get(d.get("against_voucher"), "")

# # # 	return data


# # # def get_supplier_invoice_details():
# # # 	inv_details = {}
# # # 	for d in frappe.db.sql(
# # # 		""" select name, bill_no from `tabPurchase Invoice`
# # # 		where docstatus = 1 and bill_no is not null and bill_no != '' """,
# # # 		as_dict=1,
# # # 	):
# # # 		inv_details[d.name] = d.bill_no

# # # 	return inv_details


# # # def get_balance(row, balance, debit_field, credit_field):
# # # 	balance += row.get(debit_field, 0) - row.get(credit_field, 0)

# # # 	return balance


# # # def get_columns(filters):
# # # 	if filters.get("presentation_currency"):
# # # 		currency = filters["presentation_currency"]
# # # 	else:
# # # 		if filters.get("company"):
# # # 			currency = get_company_currency(filters["company"])
# # # 		else:
# # # 			company = get_default_company()
# # # 			currency = get_company_currency(company)

# # # 	columns = [
# # # 		{
# # # 			"label": _("GL Entry"),
# # # 			"fieldname": "gl_entry",
# # # 			"fieldtype": "Link",
# # # 			"options": "GL Entry",
# # # 			"hidden": 1,
# # # 		},
# # # 		{"label": _("Posting Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 90},
# # # 		{
# # # 			"label": _("Account"),
# # # 			"fieldname": "account",
# # # 			"fieldtype": "Link",
# # # 			"options": "Account",
# # # 			"width": 180,
# # # 		},
# # # 		{
# # # 			"label": _("Debit ({0})").format(currency),
# # # 			"fieldname": "debit",
# # # 			"fieldtype": "Float",
# # # 			"width": 100,
# # # 		},
# # # 		{
# # # 			"label": _("Credit ({0})").format(currency),
# # # 			"fieldname": "credit",
# # # 			"fieldtype": "Float",
# # # 			"width": 100,
# # # 		},
# # # 		{
# # # 			"label": _("Balance ({0})").format(currency),
# # # 			"fieldname": "balance",
# # # 			"fieldtype": "Float",
# # # 			"width": 130,
# # # 		},
# # # 	]

# # # 	columns.extend(
# # # 		[
# # # 			{"label": _("Voucher Type"), "fieldname": "voucher_type", "width": 120},
# # # 			{
# # # 				"label": _("Voucher No"),
# # # 				"fieldname": "voucher_no",
# # # 				"fieldtype": "Dynamic Link",
# # # 				"options": "voucher_type",
# # # 				"width": 180,
# # # 			},
# # # 			{
# # # 				"label": _("Item Name"),
# # # 				"fieldname": "item_name",
# # # 				"fieldtype": "Data",
# # # 				# "options": "voucher_type",
# # # 				"width": 80,
# # # 			},
# # # 			{
# # # 				"label": _("Item Type"),
# # # 				"fieldname": "item_type",
# # # 				"fieldtype": "Data",
# # # 				# "options": "voucher_type",
# # # 				"width": 80,
# # # 			},
# # # 			{
# # # 				"label": _("Item Qty"),
# # # 				"fieldname": "item_qty",
# # # 				"fieldtype": "Float",
# # # 				# "options": "voucher_type",
# # # 				"width": 80,
# # # 			},
# # # 			{
# # # 				"label": _("Item Rate"),
# # # 				"fieldname": "item_rate",
# # # 				"fieldtype": "Currency",
# # # 				# "options": "voucher_type",
# # # 				"width": 80,
# # # 			},
# # # 			{"label": _("Against Account"), "fieldname": "against", "width": 120},
# # # 			{"label": _("Party Type"), "fieldname": "party_type", "width": 100},
# # # 			{"label": _("Party"), "fieldname": "party", "width": 100},
# # # 			{"label": _("Project"), "options": "Project", "fieldname": "project", "width": 100},
# # # 		]
# # # 	)

# # # 	if filters.get("include_dimensions"):
# # # 		for dim in get_accounting_dimensions(as_list=False):
# # # 			columns.append(
# # # 				{"label": _(dim.label), "options": dim.label, "fieldname": dim.fieldname, "width": 100}
# # # 			)
# # # 		columns.append(
# # # 			{"label": _("Cost Center"), "options": "Cost Center", "fieldname": "cost_center", "width": 100}
# # # 		)

# # # 	columns.extend(
# # # 		[
# # # 			{"label": _("Against Voucher Type"), "fieldname": "against_voucher_type", "width": 100},
# # # 			{
# # # 				"label": _("Against Voucher"),
# # # 				"fieldname": "against_voucher",
# # # 				"fieldtype": "Dynamic Link",
# # # 				"options": "against_voucher_type",
# # # 				"width": 100,
# # # 			},
# # # 			{"label": _("Supplier Invoice No"), "fieldname": "bill_no", "fieldtype": "Data", "width": 100},
# # # 			{"label": _("Remarks"), "fieldname": "remarks", "width": 400},
# # # 		]
# # # 	)

# # # 	return columns


# from collections import OrderedDict

# import frappe
# from frappe import _, _dict
# from frappe.utils import cstr, getdate
# from six import iteritems

# from erpnext import get_company_currency, get_default_company
# from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import (
# 	get_accounting_dimensions,
# 	get_dimension_with_children,
# )
# from erpnext.accounts.report.financial_statements import get_cost_centers_with_children
# from erpnext.accounts.report.utils import convert_to_presentation_currency, get_currency
# from erpnext.accounts.utils import get_account_currency

# # to cache translations
# TRANSLATIONS = frappe._dict()


# def execute(filters=None):
# 	if not filters:
# 		return [], []

# 	account_details = {}

# 	if filters and filters.get("print_in_account_currency") and not filters.get("account"):
# 		frappe.throw(_("Select an account to print in account currency"))

# 	for acc in frappe.db.sql("""select name, is_group from tabAccount""", as_dict=1):
# 		account_details.setdefault(acc.name, acc)

# 	if filters.get("party"):
# 		filters.party = frappe.parse_json(filters.get("party"))

# 	validate_filters(filters, account_details)

# 	validate_party(filters)

# 	filters = set_account_currency(filters)

# 	columns = get_columns(filters)

# 	update_translations()

# 	res = get_result(filters, account_details)

# 	return columns, res


# def update_translations():
# 	TRANSLATIONS.update(
# 		dict(OPENING=_("Opening"), TOTAL=_("Total"), CLOSING_TOTAL=_("Closing (Opening + Total)"))
# 	)


# def validate_filters(filters, account_details):
# 	if not filters.get("company"):
# 		frappe.throw(_("{0} is mandatory").format(_("Company")))

# 	if not filters.get("from_date") and not filters.get("to_date"):
# 		frappe.throw(
# 			_("{0} and {1} are mandatory").format(frappe.bold(_("From Date")), frappe.bold(_("To Date")))
# 		)

# 	if filters.get("account"):
# 		filters.account = frappe.parse_json(filters.get("account"))
# 		for account in filters.account:
# 			if not account_details.get(account):
# 				frappe.throw(_("Account {0} does not exists").format(account))

# 	if filters.get("account") and filters.get("group_by") == "Group by Account":
# 		filters.account = frappe.parse_json(filters.get("account"))
# 		for account in filters.account:
# 			if account_details[account].is_group == 0:
# 				frappe.throw(_("Can not filter based on Child Account, if grouped by Account"))

# 	if filters.get("voucher_no") and filters.get("group_by") in ["Group by Voucher"]:
# 		frappe.throw(_("Can not filter based on Voucher No, if grouped by Voucher"))

# 	if filters.from_date > filters.to_date:
# 		frappe.throw(_("From Date must be before To Date"))

# 	if filters.get("project"):
# 		filters.project = frappe.parse_json(filters.get("project"))

# 	if filters.get("cost_center"):
# 		filters.cost_center = frappe.parse_json(filters.get("cost_center"))


# def validate_party(filters):
# 	party_type, party = filters.get("party_type"), filters.get("party")

# 	if party and party_type:
# 		for d in party:
# 			if not frappe.db.exists(party_type, d):
# 				frappe.throw(_("Invalid {0}: {1}").format(party_type, d))


# def set_account_currency(filters):
# 	if filters.get("account") or (filters.get("party") and len(filters.party) == 1):
# 		filters["company_currency"] = frappe.get_cached_value(
# 			"Company", filters.company, "default_currency"
# 		)
# 		account_currency = None

# 		if filters.get("account"):
# 			if len(filters.get("account")) == 1:
# 				account_currency = get_account_currency(filters.account[0])
# 			else:
# 				currency = get_account_currency(filters.account[0])
# 				is_same_account_currency = True
# 				for account in filters.get("account"):
# 					if get_account_currency(account) != currency:
# 						is_same_account_currency = False
# 						break

# 				if is_same_account_currency:
# 					account_currency = currency

# 		elif filters.get("party"):
# 			gle_currency = frappe.db.get_value(
# 				"GL Entry",
# 				{"party_type": filters.party_type, "party": filters.party[0], "company": filters.company},
# 				"account_currency",
# 			)

# 			if gle_currency:
# 				account_currency = gle_currency
# 			else:
# 				account_currency = (
# 					None
# 					if filters.party_type in ["Employee", "Student", "Shareholder", "Member"]
# 					else frappe.db.get_value(filters.party_type, filters.party[0], "default_currency")
# 				)

# 		filters["account_currency"] = account_currency or filters.company_currency
# 		if filters.account_currency != filters.company_currency and not filters.presentation_currency:
# 			filters.presentation_currency = filters.account_currency

# 	return filters


# def get_result(filters, account_details):
# 	accounting_dimensions = []
# 	if filters.get("include_dimensions"):
# 		accounting_dimensions = get_accounting_dimensions()

# 	gl_entries = get_gl_entries(filters, accounting_dimensions)

# 	data = get_data_with_opening_closing(filters, account_details, accounting_dimensions, gl_entries)

# 	result = get_result_as_list(data, filters)

# 	return result


# def get_gl_entries(filters, accounting_dimensions):
# 	currency_map = get_currency(filters)
# 	select_fields = """, debit, credit, debit_in_account_currency,
# 		credit_in_account_currency """

# 	order_by_statement = "order by posting_date, account, creation"

# 	if filters.get("include_dimensions"):
# 		order_by_statement = "order by posting_date, creation"

# 	if filters.get("group_by") == "Group by Voucher":
# 		order_by_statement = "order by posting_date, voucher_type, voucher_no"
# 	if filters.get("group_by") == "Group by Account":
# 		order_by_statement = "order by account, posting_date, creation"

# 	if filters.get("include_default_book_entries"):
# 		filters["company_fb"] = frappe.db.get_value(
# 			"Company", filters.get("company"), "default_finance_book"
# 		)

# 	dimension_fields = ""
# 	if accounting_dimensions:
# 		dimension_fields = ", ".join(accounting_dimensions) + ","

# 	distributed_cost_center_query = ""
# 	if filters and filters.get("cost_center"):
# 		select_fields_with_percentage = """, debit*(DCC_allocation.percentage_allocation/100) as debit,
# 		credit*(DCC_allocation.percentage_allocation/100) as credit,
# 		debit_in_account_currency*(DCC_allocation.percentage_allocation/100) as debit_in_account_currency,
# 		credit_in_account_currency*(DCC_allocation.percentage_allocation/100) as credit_in_account_currency """

# 		distributed_cost_center_query = """
# 		UNION ALL
# 		SELECT name as gl_entry,
# 			posting_date,
# 			account,
# 			party_type,
# 			party,
# 			voucher_type,
# 			voucher_no, {dimension_fields}
# 			cost_center, project,
# 			against_voucher_type,
# 			against_voucher,
# 			account_currency,
# 			remarks, against,
# 			is_opening, `tabGL Entry`.creation {select_fields_with_percentage}
# 		FROM `tabGL Entry`,
# 		(
# 			SELECT parent, sum(percentage_allocation) as percentage_allocation
# 			FROM `tabDistributed Cost Center`
# 			WHERE cost_center IN %(cost_center)s
# 			AND parent NOT IN %(cost_center)s
# 			GROUP BY parent
# 		) as DCC_allocation
# 		WHERE company=%(company)s
# 		{conditions}
# 		AND posting_date <= %(to_date)s
# 		AND cost_center = DCC_allocation.parent
# 		""".format(
# 			dimension_fields=dimension_fields,
# 			select_fields_with_percentage=select_fields_with_percentage,
# 			conditions=get_conditions(filters).replace("and cost_center in %(cost_center)s ", ""),
# 		)

# 	gl_entries = frappe.db.sql(
# 		"""
# 		select
# 			gl.name as gl_entry, gl.posting_date as posting_date, gl.account, gl.party_type, gl.party,
# 			gl.voucher_type, gl.voucher_no, {dimension_fields}
# 			gl.cost_center, gl.project,
# 			gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# 			gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# 			si.name as sales_invoice_name,
# 			sii.qty as item_qty,
# 			sii.item_qty as qty_in_cylinder,
# 			sii.qty / 1000 as item_qty_in_ton,
# 			sii.item_name as item_name,
# 			sii.rate as item_rate,
# 			sii.amount as item_amount,
# 			sii.item_type as item_type,
# 			je.cheque_no as journal_entry_cheque_no,
# 			je.cheque_date as journal_entry_cheque_date,
# 			pr.bank as payment_receipt_bank
# 		from `tabGL Entry` gl
# 		LEFT JOIN
# 			`tabSales Invoice` si ON gl.voucher_no = si.name AND gl.voucher_type = 'Sales Invoice'
# 		LEFT JOIN
# 			`tabSales Invoice Item` sii ON sii.parent = si.name
# 		LEFT JOIN
# 			`tabJournal Entry` je ON gl.voucher_no = je.name AND gl.voucher_type = 'Journal Entry'	
# 		LEFT JOIN
# 			`tabPayments and Receipts` pr ON je.payments_and_receipts = pr.name
# 		WHERE
# 			(gl.voucher_type = 'Sales Invoice' OR gl.voucher_type = 'Journal Entry') AND gl.account = 'Debtors - SL'
# 			AND gl.company=%(company)s {conditions}
		
# 		{distributed_cost_center_query}
# 		{order_by_statement}
# 		""".format(
# 			dimension_fields=dimension_fields,
# 			select_fields=select_fields,
# 			conditions=new_conditions(filters),
# 			distributed_cost_center_query=distributed_cost_center_query,
# 			order_by_statement=order_by_statement,
			
# 		),
# 		filters,
# 		as_dict=1,
# 	)

# 	if filters.get("presentation_currency"):
# 		return convert_to_presentation_currency(gl_entries, currency_map, filters.get("company"))
# 	else:
# 		return gl_entries


# def get_conditions(filters):
# 	conditions = []

# 	if filters.get("account"):
# 		filters.account = get_accounts_with_children(filters.account)
# 		conditions.append("account in %(account)s")

# 	if filters.get("cost_center"):
# 		filters.cost_center = get_cost_centers_with_children(filters.cost_center)
# 		conditions.append("cost_center in %(cost_center)s")

# 	if filters.get("voucher_no"):
# 		conditions.append("voucher_no=%(voucher_no)s")

# 	if filters.get("group_by") == "Group by Party" and not filters.get("party_type"):
# 		conditions.append("party_type in ('Customer', 'Supplier')")

# 	if filters.get("party_type"):
# 		conditions.append("party_type=%(party_type)s")

# 	if filters.get("party"):
# 		conditions.append("party in %(party)s")

# 	if not (
# 		filters.get("account")
# 		or filters.get("party")
# 		or filters.get("group_by") in ["Group by Account", "Group by Party"]
# 	):
# 		conditions.append("posting_date >=%(from_date)s")

# 	conditions.append("(posting_date <=%(to_date)s or is_opening = 'Yes')")

# 	if filters.get("project"):
# 		conditions.append("project in %(project)s")

# 	if filters.get("finance_book"):
# 		if filters.get("include_default_book_entries"):
# 			conditions.append(
# 				"(finance_book in (%(finance_book)s, %(company_fb)s, '') OR finance_book IS NULL)"
# 			)
# 		else:
# 			conditions.append("finance_book in (%(finance_book)s)")

# 	if not filters.get("show_cancelled_entries"):
# 		conditions.append("is_cancelled = 0")

# 	from frappe.desk.reportview import build_match_conditions

# 	match_conditions = build_match_conditions("GL Entry")

# 	if match_conditions:
# 		conditions.append(match_conditions)

# 	if filters.get("include_dimensions"):
# 		accounting_dimensions = get_accounting_dimensions(as_list=False)

# 		if accounting_dimensions:
# 			for dimension in accounting_dimensions:
# 				if not dimension.disabled:
# 					if filters.get(dimension.fieldname):
# 						if frappe.get_cached_value("DocType", dimension.document_type, "is_tree"):
# 							filters[dimension.fieldname] = get_dimension_with_children(
# 								dimension.document_type, filters.get(dimension.fieldname)
# 							)
# 							conditions.append("{0} in %({0})s".format(dimension.fieldname))
# 						else:
# 							conditions.append("{0} in (%({0})s)".format(dimension.fieldname))

# 	return "and {}".format(" and ".join(conditions)) if conditions else ""

# def new_conditions(filters):
# 	conditions = []

# 	if filters.get("account"):
# 		filters.account = get_accounts_with_children(filters.account)
# 		conditions.append("gl.account in %(account)s")

# 	if filters.get("cost_center"):
# 		filters.cost_center = get_cost_centers_with_children(filters.cost_center)
# 		conditions.append("gl.cost_center in %(cost_center)s")

# 	if filters.get("voucher_no"):
# 		conditions.append("gl.voucher_no=%(voucher_no)s")

# 	if filters.get("group_by") == "Group by Party" and not filters.get("party_type"):
# 		conditions.append("gl.party_type in ('Customer', 'Supplier')")

# 	if filters.get("party_type"):
# 		conditions.append("gl.party_type=%(party_type)s")

# 	if filters.get("party"):
# 		conditions.append("gl.party in %(party)s")

# 	if not (
# 		filters.get("account")
# 		or filters.get("party")
# 		or filters.get("group_by") in ["Group by Account", "Group by Party"]
# 	):
# 		conditions.append("gl.posting_date >=%(from_date)s")

# 	conditions.append("(gl.posting_date <=%(to_date)s or gl.is_opening = 'Yes')")

# 	if filters.get("project"):
# 		conditions.append("gl.project in %(project)s")

# 	if filters.get("finance_book"):
# 		if filters.get("include_default_book_entries"):
# 			conditions.append(
# 				"(gl.finance_book in (%(finance_book)s, %(company_fb)s, '') OR finance_book IS NULL)"
# 			)
# 		else:
# 			conditions.append("gl.finance_book in (%(finance_book)s)")

# 	if not filters.get("show_cancelled_entries"):
# 		conditions.append("gl.is_cancelled = 0")

# 	from frappe.desk.reportview import build_match_conditions

# 	match_conditions = build_match_conditions("GL Entry")

# 	if match_conditions:
# 		conditions.append(match_conditions)

# 	if filters.get("include_dimensions"):
# 		accounting_dimensions = get_accounting_dimensions(as_list=False)

# 		if accounting_dimensions:
# 			for dimension in accounting_dimensions:
# 				if not dimension.disabled:
# 					if filters.get(dimension.fieldname):
# 						if frappe.get_cached_value("DocType", dimension.document_type, "is_tree"):
# 							filters[dimension.fieldname] = get_dimension_with_children(
# 								dimension.document_type, filters.get(dimension.fieldname)
# 							)
# 							conditions.append("{0} in %({0})s".format(dimension.fieldname))
# 						else:
# 							conditions.append("{0} in (%({0})s)".format(dimension.fieldname))

# 	return "and {}".format(" and ".join(conditions)) if conditions else ""

# def get_accounts_with_children(accounts):
# 	if not isinstance(accounts, list):
# 		accounts = [d.strip() for d in accounts.strip().split(",") if d]

# 	all_accounts = []
# 	for d in accounts:
# 		if frappe.db.exists("Account", d):
# 			lft, rgt = frappe.db.get_value("Account", d, ["lft", "rgt"])
# 			children = frappe.get_all("Account", filters={"lft": [">=", lft], "rgt": ["<=", rgt]})
# 			all_accounts += [c.name for c in children]
# 		else:
# 			frappe.throw(_("Account: {0} does not exist").format(d))

# 	return list(set(all_accounts))


# def get_data_with_opening_closing(filters, account_details, accounting_dimensions, gl_entries):
# 	data = []

# 	gle_map = initialize_gle_map(gl_entries, filters)

# 	totals, entries = get_accountwise_gle(filters, accounting_dimensions, gl_entries, gle_map)

# 	# Opening for filtered account
# 	data.append(totals.opening)

# 	if filters.get("group_by") != "Group by Voucher (Consolidated)":
# 		for acc, acc_dict in iteritems(gle_map):
# 			# acc
# 			if acc_dict.entries:
# 				# opening
# 				data.append({})
# 				if filters.get("group_by") != "Group by Voucher":
# 					data.append(acc_dict.totals.opening)

# 				data += acc_dict.entries

# 				# totals
# 				data.append(acc_dict.totals.total)

# 				# closing
# 				if filters.get("group_by") != "Group by Voucher":
# 					data.append(acc_dict.totals.closing)
# 		data.append({})
# 	else:
# 		data += entries

# 	# totals
# 	data.append(totals.total)

# 	# closing
# 	data.append(totals.closing)

# 	return data


# def get_totals_dict():
# 	def _get_debit_credit_dict(label):
# 		return _dict(
# 			account="'{0}'".format(label),
# 			debit=0.0,
# 			credit=0.0,
# 			debit_in_account_currency=0.0,
# 			credit_in_account_currency=0.0,
# 		)

# 	return _dict(
# 		opening=_get_debit_credit_dict(TRANSLATIONS.OPENING),
# 		total=_get_debit_credit_dict(TRANSLATIONS.TOTAL),
# 		closing=_get_debit_credit_dict(TRANSLATIONS.CLOSING_TOTAL),
# 	)


# def group_by_field(group_by):
# 	if group_by == "Group by Party":
# 		return "party"
# 	elif group_by in ["Group by Voucher (Consolidated)", "Group by Account"]:
# 		return "account"
# 	else:
# 		return "voucher_no"


# def initialize_gle_map(gl_entries, filters):
# 	gle_map = OrderedDict()
# 	group_by = group_by_field(filters.get("group_by"))

# 	for gle in gl_entries:
# 		gle_map.setdefault(gle.get(group_by), _dict(totals=get_totals_dict(), entries=[]))
# 	return gle_map


# def get_accountwise_gle(filters, accounting_dimensions, gl_entries, gle_map):
# 	totals = get_totals_dict()
# 	entries = []
# 	consolidated_gle = OrderedDict()
# 	group_by = group_by_field(filters.get("group_by"))
# 	group_by_voucher_consolidated = filters.get("group_by") == "Group by Voucher (Consolidated)"

# 	if filters.get("show_net_values_in_party_account"):
# 		account_type_map = get_account_type_map(filters.get("company"))

# 	def update_value_in_dict(data, key, gle):
# 		data[key].debit += gle.debit
# 		data[key].credit += gle.credit

# 		data[key].debit_in_account_currency += gle.debit_in_account_currency
# 		data[key].credit_in_account_currency += gle.credit_in_account_currency

# 		if filters.get("show_net_values_in_party_account") and account_type_map.get(
# 			data[key].account
# 		) in ("Receivable", "Payable"):
# 			net_value = data[key].debit - data[key].credit
# 			net_value_in_account_currency = (
# 				data[key].debit_in_account_currency - data[key].credit_in_account_currency
# 			)

# 			if net_value < 0:
# 				dr_or_cr = "credit"
# 				rev_dr_or_cr = "debit"
# 			else:
# 				dr_or_cr = "debit"
# 				rev_dr_or_cr = "credit"

# 			data[key][dr_or_cr] = abs(net_value)
# 			data[key][dr_or_cr + "_in_account_currency"] = abs(net_value_in_account_currency)
# 			data[key][rev_dr_or_cr] = 0
# 			data[key][rev_dr_or_cr + "_in_account_currency"] = 0

# 		if data[key].against_voucher and gle.against_voucher:
# 			data[key].against_voucher += ", " + gle.against_voucher

# 	from_date, to_date = getdate(filters.from_date), getdate(filters.to_date)
# 	show_opening_entries = filters.get("show_opening_entries")

# 	for gle in gl_entries:
# 		group_by_value = gle.get(group_by)

# 		if gle.posting_date < from_date or (cstr(gle.is_opening) == "Yes" and not show_opening_entries):
# 			if not group_by_voucher_consolidated:
# 				update_value_in_dict(gle_map[group_by_value].totals, "opening", gle)
# 				update_value_in_dict(gle_map[group_by_value].totals, "closing", gle)

# 			update_value_in_dict(totals, "opening", gle)
# 			update_value_in_dict(totals, "closing", gle)

# 		elif gle.posting_date <= to_date:
# 			if not group_by_voucher_consolidated:
# 				update_value_in_dict(gle_map[group_by_value].totals, "total", gle)
# 				update_value_in_dict(gle_map[group_by_value].totals, "closing", gle)
# 				update_value_in_dict(totals, "total", gle)
# 				update_value_in_dict(totals, "closing", gle)

# 				gle_map[group_by_value].entries.append(gle)

# 			elif group_by_voucher_consolidated:
# 				keylist = [
# 					gle.get("voucher_type"),
# 					gle.get("voucher_no"),
# 					gle.get("account"),
# 					gle.get("party_type"),
# 					gle.get("party"),
# 				]
# 				if filters.get("include_dimensions"):
# 					for dim in accounting_dimensions:
# 						keylist.append(gle.get(dim))
# 					keylist.append(gle.get("cost_center"))

# 				key = tuple(keylist)
# 				if key not in consolidated_gle:
# 					consolidated_gle.setdefault(key, gle)
# 				else:
# 					update_value_in_dict(consolidated_gle, key, gle)

# 	for key, value in consolidated_gle.items():
# 		update_value_in_dict(totals, "total", value)
# 		update_value_in_dict(totals, "closing", value)
# 		entries.append(value)

# 	return totals, entries


# def get_account_type_map(company):
# 	account_type_map = frappe._dict(
# 		frappe.get_all(
# 			"Account", fields=["name", "account_type"], filters={"company": company}, as_list=1
# 		)
# 	)

# 	return account_type_map


# def get_result_as_list(data, filters):
# 	balance, balance_in_account_currency = 0, 0
# 	inv_details = get_supplier_invoice_details()

# 	for d in data:
# 		if not d.get("posting_date"):
# 			balance, balance_in_account_currency = 0, 0

# 		balance = get_balance(d, balance, "debit", "credit")
# 		d["balance"] = balance

# 		d["account_currency"] = filters.account_currency
# 		d["bill_no"] = inv_details.get(d.get("against_voucher"), "")

# 	return data


# def get_supplier_invoice_details():
# 	inv_details = {}
# 	for d in frappe.db.sql(
# 		""" select name, bill_no from `tabPurchase Invoice`
# 		where docstatus = 1 and bill_no is not null and bill_no != '' """,
# 		as_dict=1,
# 	):
# 		inv_details[d.name] = d.bill_no

# 	return inv_details


# def get_balance(row, balance, debit_field, credit_field):
# 	balance += row.get(debit_field, 0) - row.get(credit_field, 0)

# 	return balance


# def get_columns(filters):
# 	if filters.get("presentation_currency"):
# 		currency = filters["presentation_currency"]
# 	else:
# 		if filters.get("company"):
# 			currency = get_company_currency(filters["company"])
# 		else:
# 			company = get_default_company()
# 			currency = get_company_currency(company)

# 	columns = [
# 		{
# 			"label": _("GL Entry"),
# 			"fieldname": "gl_entry",
# 			"fieldtype": "Link",
# 			"options": "GL Entry",
# 			"hidden": 1,
# 		},
# 		{"label": _("Posting Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 90},
# 		{
# 			"label": _("Account"),
# 			"fieldname": "account",
# 			"fieldtype": "Link",
# 			"options": "Account",
# 			"width": 180,
# 		},
# 		{
# 			"label": _("Debit ({0})").format(currency),
# 			"fieldname": "debit",
# 			"fieldtype": "Float",
# 			"width": 100,
# 		},
# 		{
# 			"label": _("Credit ({0})").format(currency),
# 			"fieldname": "credit",
# 			"fieldtype": "Float",
# 			"width": 100,
# 		},
# 		{
# 			"label": _("Balance ({0})").format(currency),
# 			"fieldname": "balance",
# 			"fieldtype": "Float",
# 			"width": 130,
# 		},
# 	]

# 	columns.extend(
# 		[
# 			{"label": _("Voucher Type"), "fieldname": "voucher_type", "width": 120},
# 			{
# 				"label": _("Voucher No"),
# 				"fieldname": "voucher_no",
# 				"fieldtype": "Dynamic Link",
# 				"options": "voucher_type",
# 				"width": 180,
# 			},
# 			{
# 				"label": _("Item Name"),
# 				"fieldname": "item_name",
# 				"fieldtype": "Data",
# 				# "options": "voucher_type",
# 				"width": 80,
# 			},
# 			{
# 				"label": _("Item Type"),
# 				"fieldname": "item_type",
# 				"fieldtype": "Data",
# 				# "options": "voucher_type",
# 				"width": 80,
# 			},
# 			{
# 				"label": _("Qty In KG"),
# 				"fieldname": "item_qty",
# 				"fieldtype": "Float",
# 				# "options": "voucher_type",
# 				"width": 80,
# 			},
# 			{
# 				"label": _("Qty In Cylinder"),
# 				"fieldname": "qty_in_cylinder",
# 				"fieldtype": "Float",
# 				# "options": "voucher_type",
# 				"width": 80,
# 			},
# 			{
# 				"label": _("Qty In Ton"),
# 				"fieldname": "item_qty_in_ton",
# 				"fieldtype": "Float",
# 				# "options": "voucher_type",
# 				"width": 80,
# 			},
# 			{
# 				"label": _("Item Rate"),
# 				"fieldname": "item_rate",
# 				"fieldtype": "Currency",
# 				# "options": "voucher_type",
# 				"width": 80,
# 			},
# 			{
# 				"label": _("Bank"),
# 				"fieldname": "payment_receipt_bank",
# 				"fieldtype": "Link",
# 				"options": "Bank",
# 				"width": 80,
# 			},
# 			{
# 				"label": _("Cheque No"),
# 				"fieldname": "journal_entry_cheque_no",
# 				"fieldtype": "Data",
# 				# "options": "voucher_type",
# 				"width": 80,
# 			},
# 			{
# 				"label": _("Cheque Date"),
# 				"fieldname": "journal_entry_cheque_date",
# 				"fieldtype": "Date",
# 				# "options": "voucher_type",
# 				"width": 80,
# 			},
# 			{"label": _("Against Account"), "fieldname": "against", "width": 120},
# 			{"label": _("Party Type"), "fieldname": "party_type", "width": 100},
# 			{"label": _("Party"), "fieldname": "party", "width": 100},
# 			{"label": _("Project"), "options": "Project", "fieldname": "project", "width": 100},
# 		]
# 	)

# 	if filters.get("include_dimensions"):
# 		for dim in get_accounting_dimensions(as_list=False):
# 			columns.append(
# 				{"label": _(dim.label), "options": dim.label, "fieldname": dim.fieldname, "width": 100}
# 			)
# 		columns.append(
# 			{"label": _("Cost Center"), "options": "Cost Center", "fieldname": "cost_center", "width": 100}
# 		)

# 	columns.extend(
# 		[
# 			{"label": _("Against Voucher Type"), "fieldname": "against_voucher_type", "width": 100},
# 			{
# 				"label": _("Against Voucher"),
# 				"fieldname": "against_voucher",
# 				"fieldtype": "Dynamic Link",
# 				"options": "against_voucher_type",
# 				"width": 100,
# 			},
# 			{"label": _("Supplier Invoice No"), "fieldname": "bill_no", "fieldtype": "Data", "width": 100},
# 			{"label": _("Remarks"), "fieldname": "remarks", "width": 400},
# 		]
# 	)

# 	return columns




# # # import frappe


# # # Copyright (c) 2015, Frappe Technologies Pvt. Ltd. and Contributors
# # # License: GNU General Public License v3. See license.txt


# # from collections import OrderedDict

# # import frappe
# # from frappe import _, _dict
# # from frappe.utils import cstr, getdate
# # from six import iteritems

# # from erpnext import get_company_currency, get_default_company
# # from erpnext.accounts.doctype.accounting_dimension.accounting_dimension import (
# # 	get_accounting_dimensions,
# # 	get_dimension_with_children,
# # )
# # from erpnext.accounts.report.financial_statements import get_cost_centers_with_children
# # from erpnext.accounts.report.utils import convert_to_presentation_currency, get_currency
# # from erpnext.accounts.utils import get_account_currency

# # # to cache translations
# # TRANSLATIONS = frappe._dict()


# # def execute(filters=None):
# # 	if not filters:
# # 		return [], []

# # 	account_details = {}

# # 	if filters and filters.get("print_in_account_currency") and not filters.get("account"):
# # 		frappe.throw(_("Select an account to print in account currency"))

# # 	for acc in frappe.db.sql("""select name, is_group from tabAccount""", as_dict=1):
# # 		account_details.setdefault(acc.name, acc)

# # 	if filters.get("party"):
# # 		filters.party = frappe.parse_json(filters.get("party"))

# # 	validate_filters(filters, account_details)

# # 	validate_party(filters)

# # 	filters = set_account_currency(filters)

# # 	columns = get_columns(filters)

# # 	update_translations()

# # 	res = get_result(filters, account_details)

# # 	return columns, res


# # def update_translations():
# # 	TRANSLATIONS.update(
# # 		dict(OPENING=_("Opening"), TOTAL=_("Total"), CLOSING_TOTAL=_("Closing (Opening + Total)"))
# # 	)


# # def validate_filters(filters, account_details):
# # 	if not filters.get("company"):
# # 		frappe.throw(_("{0} is mandatory").format(_("Company")))

# # 	if not filters.get("from_date") and not filters.get("to_date"):
# # 		frappe.throw(
# # 			_("{0} and {1} are mandatory").format(frappe.bold(_("From Date")), frappe.bold(_("To Date")))
# # 		)

# # 	if filters.get("account"):
# # 		filters.account = frappe.parse_json(filters.get("account"))
# # 		for account in filters.account:
# # 			if not account_details.get(account):
# # 				frappe.throw(_("Account {0} does not exists").format(account))

# # 	if filters.get("account") and filters.get("group_by") == "Group by Account":
# # 		filters.account = frappe.parse_json(filters.get("account"))
# # 		for account in filters.account:
# # 			if account_details[account].is_group == 0:
# # 				frappe.throw(_("Can not filter based on Child Account, if grouped by Account"))

# # 	if filters.get("voucher_no") and filters.get("group_by") in ["Group by Voucher"]:
# # 		frappe.throw(_("Can not filter based on Voucher No, if grouped by Voucher"))

# # 	if filters.from_date > filters.to_date:
# # 		frappe.throw(_("From Date must be before To Date"))

# # 	if filters.get("project"):
# # 		filters.project = frappe.parse_json(filters.get("project"))

# # 	if filters.get("cost_center"):
# # 		filters.cost_center = frappe.parse_json(filters.get("cost_center"))


# # def validate_party(filters):
# # 	party_type, party = filters.get("party_type"), filters.get("party")

# # 	if party and party_type:
# # 		for d in party:
# # 			if not frappe.db.exists(party_type, d):
# # 				frappe.throw(_("Invalid {0}: {1}").format(party_type, d))


# # def set_account_currency(filters):
# # 	if filters.get("account") or (filters.get("party") and len(filters.party) == 1):
# # 		filters["company_currency"] = frappe.get_cached_value(
# # 			"Company", filters.company, "default_currency"
# # 		)
# # 		account_currency = None

# # 		if filters.get("account"):
# # 			if len(filters.get("account")) == 1:
# # 				account_currency = get_account_currency(filters.account[0])
# # 			else:
# # 				currency = get_account_currency(filters.account[0])
# # 				is_same_account_currency = True
# # 				for account in filters.get("account"):
# # 					if get_account_currency(account) != currency:
# # 						is_same_account_currency = False
# # 						break

# # 				if is_same_account_currency:
# # 					account_currency = currency

# # 		elif filters.get("party"):
# # 			gle_currency = frappe.db.get_value(
# # 				"GL Entry",
# # 				{"party_type": filters.party_type, "party": filters.party[0], "company": filters.company},
# # 				"account_currency",
# # 			)

# # 			if gle_currency:
# # 				account_currency = gle_currency
# # 			else:
# # 				account_currency = (
# # 					None
# # 					if filters.party_type in ["Employee", "Student", "Shareholder", "Member"]
# # 					else frappe.db.get_value(filters.party_type, filters.party[0], "default_currency")
# # 				)

# # 		filters["account_currency"] = account_currency or filters.company_currency
# # 		if filters.account_currency != filters.company_currency and not filters.presentation_currency:
# # 			filters.presentation_currency = filters.account_currency

# # 	return filters


# # def get_result(filters, account_details):
# # 	accounting_dimensions = []
# # 	if filters.get("include_dimensions"):
# # 		accounting_dimensions = get_accounting_dimensions()

# # 	gl_entries = get_gl_entries(filters, accounting_dimensions, filters.get("voucher"))

# # 	data = get_data_with_opening_closing(filters, account_details, accounting_dimensions, gl_entries)

# # 	result = get_result_as_list(data, filters)

# # 	return result







# # def get_gl_entries(filters, accounting_dimensions, voucher_filter=None):
# #     currency_map = get_currency(filters)
# #     select_fields = """, debit, credit, debit_in_account_currency,
# #         credit_in_account_currency """

# #     order_by_statement = "order by posting_date, account, creation"

# #     if filters.get("include_dimensions"):
# #         order_by_statement = "order by posting_date, creation"

# #     voucher_condition = f"AND gl.voucher_type = '{voucher_filter}'" if voucher_filter else ""

# #     if filters.get("group_by") == "Group by Voucher":
# #         order_by_statement = "order by posting_date, voucher_type, voucher_no"
# #     if filters.get("group_by") == "Group by Account":
# #         order_by_statement = "order by account, posting_date, creation"

# #     if filters.get("include_default_book_entries"):
# #         filters["company_fb"] = frappe.db.get_value(
# #             "Company", filters.get("company"), "default_finance_book"
# #         )

# #     dimension_fields = ""
# #     if accounting_dimensions:
# #         dimension_fields = ", ".join(accounting_dimensions) + ","

# #     distributed_cost_center_query = ""
# #     if filters and filters.get("cost_center"):
# #         select_fields_with_percentage = """, debit*(DCC_allocation.percentage_allocation/100) as debit,
# #         credit*(DCC_allocation.percentage_allocation/100) as credit,
# #         debit_in_account_currency*(DCC_allocation.percentage_allocation/100) as debit_in_account_currency,
# #         credit_in_account_currency*(DCC_allocation.percentage_allocation/100) as credit_in_account_currency """

# #         distributed_cost_center_query = """
# #         UNION ALL
# #         SELECT name as gl_entry,
# #             gl.posting_date,
# #             gl.account,
# #             gl.party_type,
# #             gl.party,
# #             gl.voucher_type,
# #             gl.voucher_no, {dimension_fields}
# #             gl.cost_center, gl.project,
# #             gl.against_voucher_type,
# #             gl.against_voucher,
# #             gl.account_currency,
# #             gl.remarks, gl.against,
# #             gl.is_opening, `tabGL Entry`.creation gl {select_fields_with_percentage}
# #         FROM `tabGL Entry`,
# #         (
# #             SELECT parent, sum(percentage_allocation) as percentage_allocation
# #             FROM `tabDistributed Cost Center`
# #             WHERE cost_center IN %(cost_center)s
# #             AND parent NOT IN %(cost_center)s
# #             GROUP BY parent
# #         ) as DCC_allocation
# #         WHERE company=%(company)s
# #         {conditions}
# #         AND posting_date <= %(to_date)s
# #         AND cost_center = DCC_allocation.parent
# #         """.format(
# #             dimension_fields=dimension_fields,
# #             select_fields_with_percentage=select_fields_with_percentage,
# #             conditions=get_conditions(filters).replace("and cost_center in %(cost_center)s ", ""),
# #         )


# #     if filters.get("voucher") == "All":
# #         gl_entries = frappe.db.sql(
# #             """
# #             select
# #                 gl.name as gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# #                 gl.voucher_type, gl.voucher_no, {dimension_fields}
# #                 gl.cost_center, gl.project,
# #                 gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# #                 gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# #                 si.name as sales_invoice_name,
# #     			sii.qty as item_qty,
# #     			sii.item_name as item_name,
# #     			sii.rate as item_rate,
# #     			sii.amount as item_amount,
# # 				sii.item_type as item_type
# #             from `tabGL Entry` gl
# #             LEFT JOIN
# #     			`tabSales Invoice` si ON gl.voucher_no = si.name AND gl.voucher_type = 'Sales Invoice' AND gl.account = 'Debtors - SL'
# # 			LEFT JOIN
# #     			`tabSales Invoice Item` sii ON sii.parent = si.name
# # 			WHERE
# #     			(gl.voucher_type = 'Sales Invoice' AND gl.account = 'Debtors - SL')
# #     			OR
# #     			(gl.voucher_type = 'Journal Entry' AND gl.account = 'Debtors - SL') AND gl.company=%(company)s
            
# #             {distributed_cost_center_query}
# #             {order_by_statement}
# #             """.format(
# #                 dimension_fields=dimension_fields,
# #                 select_fields=select_fields,
# #                 conditions=get_conditions(filters),
# #                 distributed_cost_center_query=distributed_cost_center_query,
# #                 order_by_statement=order_by_statement,
# #                 voucher_condition=voucher_condition,
# #             ),
# #             filters,
# #             as_dict=1,
# #         )
# #     elif filters.get("voucher") == "Journal Entry":
# #         gl_entries = frappe.db.sql(
# #             """
# #             select
# #                 gl.name AS gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# #                 gl.voucher_type, gl.voucher_no, {dimension_fields}
# #                 gl.cost_center, gl.project,
# #                 gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# #                 gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields}	
# #             FROM `tabGL Entry` gl
# #             WHERE gl.voucher_type = "Journal Entry" AND gl.account = "Debtors - SL" AND gl.company=%(company)s 
# #             {distributed_cost_center_query}
# #             {order_by_statement}
# #             """.format(
# #                 dimension_fields=dimension_fields,
# #                 select_fields=select_fields,
# #                 conditions=get_conditions(filters),
# #                 distributed_cost_center_query=distributed_cost_center_query,
# #                 order_by_statement=order_by_statement,
# #             ),
# #             filters,
# #             as_dict=1,
# #         )
# #     elif filters.get("voucher") == "Sales Invoice":
# #         gl_entries = frappe.db.sql(
# #             """
# #             select
# #                 gl.name as gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# #                 gl.voucher_type, gl.voucher_no, {dimension_fields}
# #                 gl.cost_center, gl.project,
# #                 gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# #                 gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# #                 sii.qty as item_qty, sii.item_type as item_type, sii.item_name as item_name, sii.rate as item_rate, sii.amount as item_amount
# #             from `tabGL Entry` gl
# #             left join `tabSales Invoice` si on si.name = gl.voucher_no
# #             left join `tabSales Invoice Item` sii on sii.parent = si.name
# #             where gl.voucher_type = "Sales Invoice" AND gl.account = "Debtors - SL" AND gl.company=%(company)s
# #             {voucher_condition}
# #             {distributed_cost_center_query}
# #             {order_by_statement}
# #             """.format(
# #                 dimension_fields=dimension_fields,
# #                 select_fields=select_fields,
# #                 conditions=get_conditions(filters),
# #                 distributed_cost_center_query=distributed_cost_center_query,
# #                 order_by_statement=order_by_statement,
# #                 voucher_condition=voucher_condition,
# #             ),
# #             filters,
# #             as_dict=1,
# #         )	
# #     else:
# #         # Handle other voucher types or raise an exception if needed
# #         raise frappe.ValidationError(_("Invalid voucher type specified"))

# #     if filters.get("presentation_currency"):
# #         return convert_to_presentation_currency(gl_entries, currency_map, filters.get("company"))
# #     else:
# #         return gl_entries




# # # def get_gl_entries(filters, accounting_dimensions, voucher_filter=None):
# # #     currency_map = get_currency(filters)
# # #     select_fields = """, debit, credit, debit_in_account_currency,
# # #         credit_in_account_currency """

# # #     order_by_statement = "order by posting_date, account, creation"

# # #     if filters.get("include_dimensions"):
# # #         order_by_statement = "order by posting_date, creation"

# # #     voucher_condition = f"AND gl.voucher_type = '{voucher_filter}'" if voucher_filter else ""

# # #     if filters.get("group_by") == "Group by Voucher":
# # #         order_by_statement = "order by posting_date, voucher_type, voucher_no"
# # #     if filters.get("group_by") == "Group by Account":
# # #         order_by_statement = "order by account, posting_date, creation"

# # #     if filters.get("include_default_book_entries"):
# # #         filters["company_fb"] = frappe.db.get_value(
# # #             "Company", filters.get("company"), "default_finance_book"
# # #         )

# # #     dimension_fields = ""
# # #     if accounting_dimensions:
# # #         dimension_fields = ", ".join(accounting_dimensions) + ","

# # #     distributed_cost_center_query = ""
# # #     if filters and filters.get("cost_center"):
# # #         select_fields_with_percentage = """, debit*(DCC_allocation.percentage_allocation/100) as debit,
# # #         credit*(DCC_allocation.percentage_allocation/100) as credit,
# # #         debit_in_account_currency*(DCC_allocation.percentage_allocation/100) as debit_in_account_currency,
# # #         credit_in_account_currency*(DCC_allocation.percentage_allocation/100) as credit_in_account_currency """

# # #         distributed_cost_center_query = """
# # #         UNION ALL
# # #         SELECT name as gl_entry,
# # #             gl.posting_date,
# # #             gl.account,
# # #             gl.party_type,
# # #             gl.party,
# # #             gl.voucher_type,
# # #             gl.voucher_no, {dimension_fields}
# # #             gl.cost_center, gl.project,
# # #             gl.against_voucher_type,
# # #             gl.against_voucher,
# # #             gl.account_currency,
# # #             gl.remarks, gl.against,
# # #             gl.is_opening, `tabGL Entry`.creation gl {select_fields_with_percentage}
# # #         FROM `tabGL Entry`,
# # #         (
# # #             SELECT parent, sum(percentage_allocation) as percentage_allocation
# # #             FROM `tabDistributed Cost Center`
# # #             WHERE cost_center IN %(cost_center)s
# # #             AND parent NOT IN %(cost_center)s
# # #             GROUP BY parent
# # #         ) as DCC_allocation
# # #         WHERE company=%(company)s
# # #         {conditions}
# # #         AND posting_date <= %(to_date)s
# # #         AND cost_center = DCC_allocation.parent
# # #         """.format(
# # #             dimension_fields=dimension_fields,
# # #             select_fields_with_percentage=select_fields_with_percentage,
# # #             conditions=get_conditions(filters).replace("and cost_center in %(cost_center)s ", ""),
# # #         )


# # #     if filters.get("voucher") == "Sales Invoice":
# # #         gl_entries = frappe.db.sql(
# # #             """
# # #             select
# # #                 gl.name as gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # #                 gl.voucher_type, gl.voucher_no, {dimension_fields}
# # #                 gl.cost_center, gl.project,
# # #                 gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # #                 gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # #                 sii.qty as item_qty, sii.item_name as item_name, sii.rate as item_rate, sii.amount as item_amount
# # #             from `tabGL Entry` gl
# # #             left join `tabSales Invoice` si on si.name = gl.voucher_no
# # #             left join `tabSales Invoice Item` sii on sii.parent = si.name
# # #             where gl.voucher_type = "Sales Invoice" AND gl.account = "1310 - Debtors - TC" AND gl.company=%(company)s
# # #             {voucher_condition}
# # #             {distributed_cost_center_query}
# # #             {order_by_statement}
# # #             """.format(
# # #                 dimension_fields=dimension_fields,
# # #                 select_fields=select_fields,
# # #                 conditions=get_conditions(filters),
# # #                 distributed_cost_center_query=distributed_cost_center_query,
# # #                 order_by_statement=order_by_statement,
# # #                 voucher_condition=voucher_condition,
# # #             ),
# # #             filters,
# # #             as_dict=1,
# # #         )
# # #     elif filters.get("voucher") == "Journal Entry":
# # #         gl_entries = frappe.db.sql(
# # #             """
# # #             select
# # #                 gl.name AS gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # #                 gl.voucher_type, gl.voucher_no, {dimension_fields}
# # #                 gl.cost_center, gl.project,
# # #                 gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # #                 gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # #                 NULL AS item_qty, NULL AS item_name, NULL AS item_type, NULL AS item_rate, NULL AS item_amount
# # #             FROM `tabGL Entry` gl
# # #             WHERE gl.voucher_type = "Journal Entry" AND gl.company=%(company)s 
# # #             {distributed_cost_center_query}
# # #             {order_by_statement}
# # #             """.format(
# # #                 dimension_fields=dimension_fields,
# # #                 select_fields=select_fields,
# # #                 conditions=get_conditions(filters),
# # #                 distributed_cost_center_query=distributed_cost_center_query,
# # #                 order_by_statement=order_by_statement,
# # #             ),
# # #             filters,
# # #             as_dict=1,
# # #         )
# # # 	elif filters.get("voucher") == "All":
# # # 		gl_entries = frappe.db.sql(
# # # 			"""
# # # 			SELECT
# # # 				gl.name AS gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # # 				gl.voucher_type, gl.voucher_no, {dimension_fields}
# # # 				gl.cost_center, gl.project,
# # # 				gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # # 				gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # # 				sii.qty AS item_qty, sii.item_name AS item_name, sii.item_type AS item_type, sii.rate AS item_rate, sii.amount AS item_amount
# # # 			FROM `tabGL Entry` gl
# # # 			LEFT JOIN `tabSales Invoice` si ON si.name = gl.voucher_no
# # # 			LEFT JOIN `tabSales Invoice Item` sii ON sii.parent = si.name
# # # 			WHERE (gl.voucher_type = "Sales Invoice" OR gl.voucher_type = "Journal Entry") AND gl.company=%(company)s 
# # # 			{voucher_condition}
# # # 			{distributed_cost_center_query}
# # # 			{order_by_statement}

# # # 			UNION

# # # 			SELECT
# # # 				gl.name AS gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # # 				gl.voucher_type, gl.voucher_no, {dimension_fields}
# # # 				gl.cost_center, gl.project,
# # # 				gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # # 				gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # # 				NULL AS item_qty, NULL AS item_name, NULL AS item_type, NULL AS item_rate, NULL AS item_amount
# # # 			FROM `tabGL Entry` gl
# # # 			WHERE (gl.voucher_type = "Sales Invoice" OR gl.voucher_type = "Journal Entry") AND gl.company=%(company)s 
# # # 			{distributed_cost_center_query}
# # # 			{order_by_statement}
# # # 			""".format(
# # # 				dimension_fields=dimension_fields,
# # # 				select_fields=select_fields,
# # # 				conditions=get_conditions(filters),
# # # 				voucher_condition=voucher_condition,
# # # 				distributed_cost_center_query=distributed_cost_center_query,
# # # 				order_by_statement=order_by_statement,
# # # 			),
# # # 			filters,
# # # 			as_dict=1,
# # #     	)	
# # #     else:
# # #         # Handle other voucher types or raise an exception if needed
# # #         raise frappe.ValidationError(_("Invalid voucher type specified"))

# # #     if filters.get("presentation_currency"):
# # #         return convert_to_presentation_currency(gl_entries, currency_map, filters.get("company"))
# # #     else:
# # #         return gl_entries




# # # def get_gl_entries(filters, accounting_dimensions, voucher_filter=None):
# # # 	currency_map = get_currency(filters)
# # # 	select_fields = """, debit, credit, debit_in_account_currency,
# # # 		credit_in_account_currency """

# # # 	order_by_statement = "order by posting_date, account, creation"

# # # 	if filters.get("include_dimensions"):
# # # 		order_by_statement = "order by posting_date, creation"

# # # 	voucher_condition = f"AND gl.voucher_type = '{voucher_filter}'" if voucher_filter else ""	

# # # 	if filters.get("group_by") == "Group by Voucher":
# # # 		order_by_statement = "order by posting_date, voucher_type, voucher_no"
# # # 	if filters.get("group_by") == "Group by Account":
# # # 		order_by_statement = "order by account, posting_date, creation"

# # # 	if filters.get("include_default_book_entries"):
# # # 		filters["company_fb"] = frappe.db.get_value(
# # # 			"Company", filters.get("company"), "default_finance_book"
# # # 		)

# # # 	dimension_fields = ""
# # # 	if accounting_dimensions:
# # # 		dimension_fields = ", ".join(accounting_dimensions) + ","

# # # 	distributed_cost_center_query = ""
# # # 	if filters and filters.get("cost_center"):
# # # 		select_fields_with_percentage = """, debit*(DCC_allocation.percentage_allocation/100) as debit,
# # # 		credit*(DCC_allocation.percentage_allocation/100) as credit,
# # # 		debit_in_account_currency*(DCC_allocation.percentage_allocation/100) as debit_in_account_currency,
# # # 		credit_in_account_currency*(DCC_allocation.percentage_allocation/100) as credit_in_account_currency """

# # # 		distributed_cost_center_query = """
# # # 		UNION ALL
# # # 		SELECT name as gl_entry,
# # # 			gl.posting_date,
# # # 			gl.account,
# # # 			gl.party_type,
# # # 			gl.party,
# # # 			gl.voucher_type,
# # # 			gl.voucher_no, {dimension_fields}
# # # 			gl.cost_center, gl.project,
# # # 			gl.against_voucher_type,
# # # 			gl.against_voucher,
# # # 			gl.account_currency,
# # # 			gl.remarks, gl.against,
# # # 			gl.is_opening, `tabGL Entry`.creation gl {select_fields_with_percentage}
# # # 		FROM `tabGL Entry`,
# # # 		(
# # # 			SELECT parent, sum(percentage_allocation) as percentage_allocation
# # # 			FROM `tabDistributed Cost Center`
# # # 			WHERE cost_center IN %(cost_center)s
# # # 			AND parent NOT IN %(cost_center)s
# # # 			GROUP BY parent
# # # 		) as DCC_allocation
# # # 		WHERE company=%(company)s
# # # 		{conditions}
# # # 		AND posting_date <= %(to_date)s
# # # 		AND cost_center = DCC_allocation.parent
# # # 		""".format(
# # # 			dimension_fields=dimension_fields,
# # # 			select_fields_with_percentage=select_fields_with_percentage,
# # # 			conditions=get_conditions(filters).replace("and cost_center in %(cost_center)s ", ""),
# # # 		)
	

# # # 	if filters.get("voucher") == "Sales Invoice":
# # # 		gl_entries = frappe.db.sql(
# # # 			"""
# # # 			select
# # # 				gl.name as gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # # 				gl.voucher_type, gl.voucher_no, {dimension_fields}
# # # 				gl.cost_center, gl.project,
# # # 				gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # # 				gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # # 				sii.qty as item_qty, sii.item_name as item_name, sii.rate as item_rate, sii.amount as item_amount
# # # 			from `tabGL Entry` gl
# # # 			left join `tabSales Invoice` si on si.name = gl.voucher_no
# # # 			left join `tabSales Invoice Item` sii on sii.parent = si.name
# # # 			where gl.voucher_type = "Sales Invoice" AND gl.account = "1310 - Debtors - TC" AND gl.company=%(company)s 
# # # 			{voucher_condition}
# # # 			{distributed_cost_center_query}
# # # 			{order_by_statement}
# # # 			""".format(
# # # 				dimension_fields=dimension_fields,
# # # 				select_fields=select_fields,
# # # 				conditions=get_conditions(filters),
# # # 				distributed_cost_center_query=distributed_cost_center_query,
# # # 				order_by_statement=order_by_statement,
# # # 				voucher_condition=voucher_condition,
# # # 			),
# # # 			filters,
# # # 			as_dict=1,
# # # 		)
# # # 	elif filters.get("voucher") == "Journal Entry":
# # # 		gl_entries = frappe.db.sql(
# # # 			"""
# # # 			select
# # # 				gl.name AS gl_entry, gl.posting_date, gl.account, gl.party_type, gl.party,
# # # 				gl.voucher_type, gl.voucher_no, {dimension_fields}
# # # 				gl.cost_center, gl.project,
# # # 				gl.against_voucher_type, gl.against_voucher, gl.account_currency,
# # # 				gl.remarks, gl.against, gl.is_opening, gl.creation {select_fields},
# # # 				NULL AS item_qty, NULL AS item_name, NULL AS item_type, NULL AS item_rate, NULL AS item_amount
# # # 			FROM `tabGL Entry` gl
# # # 			WHERE gl.voucher_type = "Journal Entry" AND gl.company=%(company)s 
# # # 			{distributed_cost_center_query}
# # # 			{order_by_statement}
# # # 			""".format(
# # # 				dimension_fields=dimension_fields,
# # # 				select_fields=select_fields,
# # # 				conditions=get_conditions(filters),
# # # 				distributed_cost_center_query=distributed_cost_center_query,
# # # 				order_by_statement=order_by_statement,
# # # 			),
# # # 			filters,
# # # 			as_dict=1,
# # # 		)
# # # 	else:
# # #     # Handle other voucher types or raise an exception if needed
# # #     raise frappe.ValidationError(_("Invalid voucher type specified"))

# # # 	if filters.get("presentation_currency"):
# # # 		return convert_to_presentation_currency(gl_entries, currency_map, filters.get("company"))
# # # 	else:
# # # 		return gl_entries


# # def get_conditions(filters):
# # 	conditions = []

# # 	if filters.get("account"):
# # 		filters.account = get_accounts_with_children(filters.account)
# # 		conditions.append("account in %(account)s")

# # 	if filters.get("cost_center"):
# # 		filters.cost_center = get_cost_centers_with_children(filters.cost_center)
# # 		conditions.append("cost_center in %(cost_center)s")

# # 	if filters.get("voucher_no"):
# # 		conditions.append("voucher_no=%(voucher_no)s")

# # 	if filters.get("group_by") == "Group by Party" and not filters.get("party_type"):
# # 		conditions.append("party_type in ('Customer', 'Supplier')")

# # 	if filters.get("party_type"):
# # 		conditions.append("party_type=%(party_type)s")

# # 	if filters.get("party"):
# # 		conditions.append("party in %(party)s")

# # 	if not (
# # 		filters.get("account")
# # 		or filters.get("party")
# # 		or filters.get("group_by") in ["Group by Account", "Group by Party"]
# # 	):
# # 		conditions.append("posting_date >=%(from_date)s")

# # 	conditions.append("(posting_date <=%(to_date)s or is_opening = 'Yes')")

# # 	if filters.get("project"):
# # 		conditions.append("project in %(project)s")

# # 	if filters.get("finance_book"):
# # 		if filters.get("include_default_book_entries"):
# # 			conditions.append(
# # 				"(finance_book in (%(finance_book)s, %(company_fb)s, '') OR finance_book IS NULL)"
# # 			)
# # 		else:
# # 			conditions.append("finance_book in (%(finance_book)s)")

# # 	if not filters.get("show_cancelled_entries"):
# # 		conditions.append("is_cancelled = 0")

# # 	from frappe.desk.reportview import build_match_conditions

# # 	match_conditions = build_match_conditions("GL Entry")

# # 	if match_conditions:
# # 		conditions.append(match_conditions)

# # 	if filters.get("include_dimensions"):
# # 		accounting_dimensions = get_accounting_dimensions(as_list=False)

# # 		if accounting_dimensions:
# # 			for dimension in accounting_dimensions:
# # 				if not dimension.disabled:
# # 					if filters.get(dimension.fieldname):
# # 						if frappe.get_cached_value("DocType", dimension.document_type, "is_tree"):
# # 							filters[dimension.fieldname] = get_dimension_with_children(
# # 								dimension.document_type, filters.get(dimension.fieldname)
# # 							)
# # 							conditions.append("{0} in %({0})s".format(dimension.fieldname))
# # 						else:
# # 							conditions.append("{0} in (%({0})s)".format(dimension.fieldname))

# # 	return "and {}".format(" and ".join(conditions)) if conditions else ""


# # def get_accounts_with_children(accounts):
# # 	if not isinstance(accounts, list):
# # 		accounts = [d.strip() for d in accounts.strip().split(",") if d]

# # 	all_accounts = []
# # 	for d in accounts:
# # 		if frappe.db.exists("Account", d):
# # 			lft, rgt = frappe.db.get_value("Account", d, ["lft", "rgt"])
# # 			children = frappe.get_all("Account", filters={"lft": [">=", lft], "rgt": ["<=", rgt]})
# # 			all_accounts += [c.name for c in children]
# # 		else:
# # 			frappe.throw(_("Account: {0} does not exist").format(d))

# # 	return list(set(all_accounts))


# # def get_data_with_opening_closing(filters, account_details, accounting_dimensions, gl_entries):
# # 	data = []

# # 	gle_map = initialize_gle_map(gl_entries, filters)

# # 	totals, entries = get_accountwise_gle(filters, accounting_dimensions, gl_entries, gle_map)

# # 	# Opening for filtered account
# # 	data.append(totals.opening)

# # 	if filters.get("group_by") != "Group by Voucher (Consolidated)":
# # 		for acc, acc_dict in iteritems(gle_map):
# # 			# acc
# # 			if acc_dict.entries:
# # 				# opening
# # 				data.append({})
# # 				if filters.get("group_by") != "Group by Voucher":
# # 					data.append(acc_dict.totals.opening)

# # 				data += acc_dict.entries

# # 				# totals
# # 				data.append(acc_dict.totals.total)

# # 				# closing
# # 				if filters.get("group_by") != "Group by Voucher":
# # 					data.append(acc_dict.totals.closing)
# # 		data.append({})
# # 	else:
# # 		data += entries

# # 	# totals
# # 	data.append(totals.total)

# # 	# closing
# # 	data.append(totals.closing)

# # 	return data


# # def get_totals_dict():
# # 	def _get_debit_credit_dict(label):
# # 		return _dict(
# # 			account="'{0}'".format(label),
# # 			debit=0.0,
# # 			credit=0.0,
# # 			debit_in_account_currency=0.0,
# # 			credit_in_account_currency=0.0,
# # 		)

# # 	return _dict(
# # 		opening=_get_debit_credit_dict(TRANSLATIONS.OPENING),
# # 		total=_get_debit_credit_dict(TRANSLATIONS.TOTAL),
# # 		closing=_get_debit_credit_dict(TRANSLATIONS.CLOSING_TOTAL),
# # 	)


# # def group_by_field(group_by):
# # 	if group_by == "Group by Party":
# # 		return "party"
# # 	elif group_by in ["Group by Voucher (Consolidated)", "Group by Account"]:
# # 		return "account"
# # 	else:
# # 		return "voucher_no"


# # def initialize_gle_map(gl_entries, filters):
# # 	gle_map = OrderedDict()
# # 	group_by = group_by_field(filters.get("group_by"))

# # 	for gle in gl_entries:
# # 		gle_map.setdefault(gle.get(group_by), _dict(totals=get_totals_dict(), entries=[]))
# # 	return gle_map


# # def get_accountwise_gle(filters, accounting_dimensions, gl_entries, gle_map):
# # 	totals = get_totals_dict()
# # 	entries = []
# # 	consolidated_gle = OrderedDict()
# # 	group_by = group_by_field(filters.get("group_by"))
# # 	group_by_voucher_consolidated = filters.get("group_by") == "Group by Voucher (Consolidated)"

# # 	if filters.get("show_net_values_in_party_account"):
# # 		account_type_map = get_account_type_map(filters.get("company"))

# # 	def update_value_in_dict(data, key, gle):
# # 		data[key].debit += gle.debit
# # 		data[key].credit += gle.credit

# # 		data[key].debit_in_account_currency += gle.debit_in_account_currency
# # 		data[key].credit_in_account_currency += gle.credit_in_account_currency

# # 		if filters.get("show_net_values_in_party_account") and account_type_map.get(
# # 			data[key].account
# # 		) in ("Receivable", "Payable"):
# # 			net_value = data[key].debit - data[key].credit
# # 			net_value_in_account_currency = (
# # 				data[key].debit_in_account_currency - data[key].credit_in_account_currency
# # 			)

# # 			if net_value < 0:
# # 				dr_or_cr = "credit"
# # 				rev_dr_or_cr = "debit"
# # 			else:
# # 				dr_or_cr = "debit"
# # 				rev_dr_or_cr = "credit"

# # 			data[key][dr_or_cr] = abs(net_value)
# # 			data[key][dr_or_cr + "_in_account_currency"] = abs(net_value_in_account_currency)
# # 			data[key][rev_dr_or_cr] = 0
# # 			data[key][rev_dr_or_cr + "_in_account_currency"] = 0

# # 		if data[key].against_voucher and gle.against_voucher:
# # 			data[key].against_voucher += ", " + gle.against_voucher

# # 	from_date, to_date = getdate(filters.from_date), getdate(filters.to_date)
# # 	show_opening_entries = filters.get("show_opening_entries")

# # 	for gle in gl_entries:
# # 		group_by_value = gle.get(group_by)

# # 		if gle.posting_date < from_date or (cstr(gle.is_opening) == "Yes" and not show_opening_entries):
# # 			if not group_by_voucher_consolidated:
# # 				update_value_in_dict(gle_map[group_by_value].totals, "opening", gle)
# # 				update_value_in_dict(gle_map[group_by_value].totals, "closing", gle)

# # 			update_value_in_dict(totals, "opening", gle)
# # 			update_value_in_dict(totals, "closing", gle)

# # 		elif gle.posting_date <= to_date:
# # 			if not group_by_voucher_consolidated:
# # 				update_value_in_dict(gle_map[group_by_value].totals, "total", gle)
# # 				update_value_in_dict(gle_map[group_by_value].totals, "closing", gle)
# # 				update_value_in_dict(totals, "total", gle)
# # 				update_value_in_dict(totals, "closing", gle)

# # 				gle_map[group_by_value].entries.append(gle)

# # 			elif group_by_voucher_consolidated:
# # 				keylist = [
# # 					gle.get("voucher_type"),
# # 					gle.get("voucher_no"),
# # 					gle.get("account"),
# # 					gle.get("party_type"),
# # 					gle.get("party"),
# # 				]
# # 				if filters.get("include_dimensions"):
# # 					for dim in accounting_dimensions:
# # 						keylist.append(gle.get(dim))
# # 					keylist.append(gle.get("cost_center"))

# # 				key = tuple(keylist)
# # 				if key not in consolidated_gle:
# # 					consolidated_gle.setdefault(key, gle)
# # 				else:
# # 					update_value_in_dict(consolidated_gle, key, gle)

# # 	for key, value in consolidated_gle.items():
# # 		update_value_in_dict(totals, "total", value)
# # 		update_value_in_dict(totals, "closing", value)
# # 		entries.append(value)

# # 	return totals, entries


# # def get_account_type_map(company):
# # 	account_type_map = frappe._dict(
# # 		frappe.get_all(
# # 			"Account", fields=["name", "account_type"], filters={"company": company}, as_list=1
# # 		)
# # 	)

# # 	return account_type_map


# # def get_result_as_list(data, filters):
# # 	balance, balance_in_account_currency = 0, 0
# # 	inv_details = get_supplier_invoice_details()

# # 	for d in data:
# # 		if not d.get("posting_date"):
# # 			balance, balance_in_account_currency = 0, 0

# # 		balance = get_balance(d, balance, "debit", "credit")
# # 		d["balance"] = balance

# # 		d["account_currency"] = filters.account_currency
# # 		d["bill_no"] = inv_details.get(d.get("against_voucher"), "")

# # 	return data


# # def get_supplier_invoice_details():
# # 	inv_details = {}
# # 	for d in frappe.db.sql(
# # 		""" select name, bill_no from `tabPurchase Invoice`
# # 		where docstatus = 1 and bill_no is not null and bill_no != '' """,
# # 		as_dict=1,
# # 	):
# # 		inv_details[d.name] = d.bill_no

# # 	return inv_details


# # def get_balance(row, balance, debit_field, credit_field):
# # 	balance += row.get(debit_field, 0) - row.get(credit_field, 0)

# # 	return balance


# # def get_columns(filters):
# # 	if filters.get("presentation_currency"):
# # 		currency = filters["presentation_currency"]
# # 	else:
# # 		if filters.get("company"):
# # 			currency = get_company_currency(filters["company"])
# # 		else:
# # 			company = get_default_company()
# # 			currency = get_company_currency(company)

# # 	columns = [
# # 		{
# # 			"label": _("GL Entry"),
# # 			"fieldname": "gl_entry",
# # 			"fieldtype": "Link",
# # 			"options": "GL Entry",
# # 			"hidden": 1,
# # 		},
# # 		{"label": _("Posting Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 90},
# # 		{
# # 			"label": _("Account"),
# # 			"fieldname": "account",
# # 			"fieldtype": "Link",
# # 			"options": "Account",
# # 			"width": 180,
# # 		},
# # 		{
# # 			"label": _("Debit ({0})").format(currency),
# # 			"fieldname": "debit",
# # 			"fieldtype": "Float",
# # 			"width": 100,
# # 		},
# # 		{
# # 			"label": _("Credit ({0})").format(currency),
# # 			"fieldname": "credit",
# # 			"fieldtype": "Float",
# # 			"width": 100,
# # 		},
# # 		{
# # 			"label": _("Balance ({0})").format(currency),
# # 			"fieldname": "balance",
# # 			"fieldtype": "Float",
# # 			"width": 130,
# # 		},
# # 	]

# # 	columns.extend(
# # 		[
# # 			{"label": _("Voucher Type"), "fieldname": "voucher_type", "width": 120},
# # 			{
# # 				"label": _("Voucher No"),
# # 				"fieldname": "voucher_no",
# # 				"fieldtype": "Dynamic Link",
# # 				"options": "voucher_type",
# # 				"width": 180,
# # 			},
# # 			{
# # 				"label": _("Item Name"),
# # 				"fieldname": "item_name",
# # 				"fieldtype": "Data",
# # 				# "options": "voucher_type",
# # 				"width": 80,
# # 			},
# # 			{
# # 				"label": _("Item Type"),
# # 				"fieldname": "item_type",
# # 				"fieldtype": "Data",
# # 				# "options": "voucher_type",
# # 				"width": 80,
# # 			},
# # 			{
# # 				"label": _("Item Qty"),
# # 				"fieldname": "item_qty",
# # 				"fieldtype": "Float",
# # 				# "options": "voucher_type",
# # 				"width": 80,
# # 			},
# # 			{
# # 				"label": _("Item Rate"),
# # 				"fieldname": "item_rate",
# # 				"fieldtype": "Currency",
# # 				# "options": "voucher_type",
# # 				"width": 80,
# # 			},
# # 			{"label": _("Against Account"), "fieldname": "against", "width": 120},
# # 			{"label": _("Party Type"), "fieldname": "party_type", "width": 100},
# # 			{"label": _("Party"), "fieldname": "party", "width": 100},
# # 			{"label": _("Project"), "options": "Project", "fieldname": "project", "width": 100},
# # 		]
# # 	)

# # 	if filters.get("include_dimensions"):
# # 		for dim in get_accounting_dimensions(as_list=False):
# # 			columns.append(
# # 				{"label": _(dim.label), "options": dim.label, "fieldname": dim.fieldname, "width": 100}
# # 			)
# # 		columns.append(
# # 			{"label": _("Cost Center"), "options": "Cost Center", "fieldname": "cost_center", "width": 100}
# # 		)

# # 	columns.extend(
# # 		[
# # 			{"label": _("Against Voucher Type"), "fieldname": "against_voucher_type", "width": 100},
# # 			{
# # 				"label": _("Against Voucher"),
# # 				"fieldname": "against_voucher",
# # 				"fieldtype": "Dynamic Link",
# # 				"options": "against_voucher_type",
# # 				"width": 100,
# # 			},
# # 			{"label": _("Supplier Invoice No"), "fieldname": "bill_no", "fieldtype": "Data", "width": 100},
# # 			{"label": _("Remarks"), "fieldname": "remarks", "width": 400},
# # 		]
# # 	)

# # 	return columns
