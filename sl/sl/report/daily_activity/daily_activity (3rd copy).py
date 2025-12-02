# # # Copyright (c) 2024, hammad and contributors
# # # For license information, please see license.txt
import frappe
from frappe import _


def execute(filters=None):
    columns = [
        _("Company") + ":Link/Company:120",
        _("Customer") + ":Link/Customer:120",
        _("Customer Name") + ":Data:120",
        _("Grand Total") + ":Currency:120",
    ]

    item_types = ["Commercial", "Fiber Domestic", "Domestic", "Regular"]

    for item_type in item_types:
        columns.extend([
            _(item_type) + ":Float:120",
            _(item_type + " Rate") + ":Currency:120",
            _(item_type + " Total") + ":Currency:120"
        ])

    columns.append(_("Total / 1000") + ":Currency:120")

    # Fetch data for the current day
    current_day_columns, current_day_data = get_sales_data(filters)

    # Fetch data for the previous day
    previous_day_filters = filters.copy()
    previous_day_filters["to_date"] = frappe.utils.add_days(filters.get("from_date"), -1)
    previous_day_filters["from_date"] = previous_day_filters["to_date"]
    previous_day_columns, previous_day_data = get_sales_data(previous_day_filters)

    # Calculate total for the previous day excluding the "Total / 1000" column
    previous_day_total_index = len(previous_day_columns) - 1  # Index of the "Total / 1000" column
    previous_day_total = sum(row[previous_day_total_index] for row in previous_day_data[1:]) if previous_day_data else 0

    # Insert previous day heading and total into current day data
    heading_row_prev = ["<h5>" + _("Prev Total Sale") + "</h5>"] + [""] * (len(current_day_columns) - 2)
    heading_row_prev.append(previous_day_total)
    current_day_data.insert(0, heading_row_prev)

    # Calculate total sale for today
    total_sale_today = sum(row[-1] for row in current_day_data[1:])

    # Calculate today sales (Total Sale - Prev Total Sale)
    today_sales = (total_sale_today / 2) + previous_day_total

    # Insert today sales heading
    heading_row_today = ["<h5>" + _("Total Sales") + "</h5>"] + [""] * (len(current_day_columns) - 2)
    heading_row_today.append(today_sales)
    current_day_data.insert(0, heading_row_today)

    return current_day_columns, current_day_data

# Rest of your code remains the same...


def get_sales_data(filters):
    columns = [
        _("Company") + ":Link/Company:120",
        _("Customer") + ":Link/Customer:120",
        _("Customer Name") + ":Data:120",
        _("Sale Amount (Rs.)") + ":Currency:120",
    ]

    item_types = ["Commercial", "Fiber Domestic", "Domestic", "Regular"]

    for item_type in item_types:
        columns.extend([
            _(item_type) + ":Float:120",
            _(item_type + " Rate") + ":Currency:120",
            _(item_type + " Total") + ":Currency:120"
        ])

    columns.append(_("Sale (MT)") + ":Currency:120")

    data = []

    # Fetch sales invoices data based on the filters
    sales_invoices = get_sales_invoices(filters)

    total_sum_1000 = 0  

    for invoice in sales_invoices:
        row = [
            invoice.get("company"),
            invoice.get("customer"),
            invoice.get("customer_name"),
            invoice.get("grand_total")
        ]

        item_type_data = {item_type: {"qty": 0, "rate": 0} for item_type in item_types}

        for item in invoice["items"]:
            item_type = item.get("item_type")
            if item_type in item_types:
                item_type_data[item_type]["qty"] += item.get("qty")
                item_type_data[item_type]["rate"] = item.get("rate")

        total_sum = 0
        for item_type in item_types:
            total = item_type_data[item_type]["qty"] * item_type_data[item_type]["rate"]
            row.extend([item_type_data[item_type]["qty"], item_type_data[item_type]["rate"], total])
            total_sum += total

        row.append(total_sum / 1000)
        data.append(row)

        total_sum_1000 += total_sum / 1000

    # Prepend the heading row with the total sum for "Total / 1000" column
    heading_row = ["<h5>" + _("Today Sale") + "</h5>"] + [""] * (len(columns) - 2)  # Big heading row
    heading_row.append(total_sum_1000)  # Small total sum value without string conversion
    data.insert(0, heading_row)

    return columns, data


def get_sales_invoices(filters):
    conditions = ""

    if filters.get("from_date"):
        conditions += f" AND si.posting_date >= '{filters.get('from_date')}'"

    if filters.get("to_date"):
        conditions += f" AND si.posting_date <= '{filters.get('to_date')}'"

    if filters.get("company"):
        conditions += f" AND si.company = '{filters.get('company')}'"

    if filters.get("customer"):
        conditions += f" AND si.customer = '{filters.get('customer')}'"

    sales_invoices = frappe.db.sql(
        f"""
        SELECT
            si.name as invoice_id, si.company, si.customer, si.customer_name, si.grand_total, 
            sii.item_type, sii.qty, sii.rate
        FROM
            `tabSales Invoice` si
        LEFT JOIN
            `tabSales Invoice Item` sii ON si.name = sii.parent
        WHERE
            si.docstatus = 1 {conditions}
        """,
        as_dict=True,
    )

    grouped_invoices = {}
    for invoice in sales_invoices:
        invoice_id = invoice.pop("invoice_id")
        if invoice_id not in grouped_invoices:
            grouped_invoices[invoice_id] = {"items": [], **invoice}
        grouped_invoices[invoice_id]["items"].append(invoice)

    return list(grouped_invoices.values())


def get_filters():
    return [
        _("Posting Date") + ":Date",
        _("Company") + ":Link/Company",
        _("Customer") + ":Link/Customer"
    ]



# execute
#     filters_prev_date["from_date"] -= frappe.utils.timedelta(days=1)
# AttributeError: module 'frappe.utils' has no attribute 'timedelta'

# import frappe
# from frappe import _


# def execute(filters=None):
#     columns = [
#         _("Company") + ":Link/Company:120",
#         _("Customer") + ":Link/Customer:120",
#         _("Customer Name") + ":Data:120",
#         _("Grand Total") + ":Currency:120",
#     ]

#     item_types = ["Commercial", "Fiber Domestic", "Domestic", "Regular"]

#     for item_type in item_types:
#         columns.extend([
#             _(item_type) + ":Float:120",
#             _(item_type + " Rate") + ":Currency:120",
#             _(item_type + " Total") + ":Currency:120"
#         ])

#     columns.append(_("Total / 1000") + ":Currency:120")

#     data = []

#     sales_invoices = get_sales_invoices(filters)

#     total_sum_1000 = 0  

#     for invoice in sales_invoices:
#         row = [
#             invoice.get("company"),
#             invoice.get("customer"),
#             invoice.get("customer_name"),
#             invoice.get("grand_total")
#         ]

#         item_type_data = {item_type: {"qty": 0, "rate": 0} for item_type in item_types}

#         for item in invoice["items"]:
#             item_type = item.get("item_type")
#             if item_type in item_types:
#                 item_type_data[item_type]["qty"] += item.get("qty")
#                 item_type_data[item_type]["rate"] = item.get("rate")

#         total_sum = 0
#         for item_type in item_types:
#             total = item_type_data[item_type]["qty"] * item_type_data[item_type]["rate"]
#             row.extend([item_type_data[item_type]["qty"], item_type_data[item_type]["rate"], total])
#             total_sum += total

#         row.append(total_sum / 1000)
#         data.append(row)

#         total_sum_1000 += total_sum / 1000

#     # Prepend the heading row with the total sum for "Total / 1000" column
#     heading_row = ["<h4>" + _("Total Sale") + "</h4>"] + [""] * (len(columns) - 2)  # Big heading row
#     heading_row.append(total_sum_1000)  # Small total sum value without string conversion
#     data.insert(0, heading_row)

#     return columns, data


# def get_sales_invoices(filters):
#     conditions = ""

#     if filters.get("from_date"):
#         conditions += f" AND si.posting_date >= '{filters.get('from_date')}'"

#     if filters.get("to_date"):
#         conditions += f" AND si.posting_date <= '{filters.get('to_date')}'"

#     if filters.get("company"):
#         conditions += f" AND si.company = '{filters.get('company')}'"

#     if filters.get("customer"):
#         conditions += f" AND si.customer = '{filters.get('customer')}'"

#     sales_invoices = frappe.db.sql(
#         f"""
#         SELECT
#             si.name as invoice_id, si.company, si.customer, si.customer_name, si.grand_total, 
#             sii.item_type, sii.qty, sii.rate
#         FROM
#             `tabSales Invoice` si
#         LEFT JOIN
#             `tabSales Invoice Item` sii ON si.name = sii.parent
#         WHERE
#             si.docstatus = 1 {conditions}
#         """,
#         as_dict=True,
#     )

#     grouped_invoices = {}
#     for invoice in sales_invoices:
#         invoice_id = invoice.pop("invoice_id")
#         if invoice_id not in grouped_invoices:
#             grouped_invoices[invoice_id] = {"items": [], **invoice}
#         grouped_invoices[invoice_id]["items"].append(invoice)

#     return list(grouped_invoices.values())


# def get_filters():
#     return [
#         _("Posting Date") + ":Date",
#         _("Company") + ":Link/Company",
#         _("Customer") + ":Link/Customer"
#     ]






# import frappe
# from frappe import _


# def execute(filters=None):
#     columns = [
#         _("Company") + ":Link/Company:120",
#         _("Customer") + ":Link/Customer:120",
#         _("Customer Name") + ":Data:120",
#         _("Grand Total") + ":Currency:120",
#     ]

#     item_types = ["Commercial", "Fiber Domestic", "Domestic", "Regular"]

#     for item_type in item_types:
#         columns.extend([
#             _(item_type) + ":Float:120",
#             _(item_type + " Rate") + ":Currency:120",
#             _(item_type + " Total") + ":Currency:120"
#         ])

#     columns.append(_("Total / 1000") + ":Currency:120")

#     data = []

#     sales_invoices = get_sales_invoices(filters)

#     for invoice in sales_invoices:
#         row = [
#             invoice.get("company"),
#             invoice.get("customer"),
#             invoice.get("customer_name"),
#             invoice.get("grand_total")
#         ]

#         item_type_data = {item_type: {"qty": 0, "rate": 0} for item_type in item_types}

#         for item in invoice["items"]:
#             item_type = item.get("item_type")
#             if item_type in item_types:
#                 item_type_data[item_type]["qty"] += item.get("qty")
#                 item_type_data[item_type]["rate"] = item.get("rate")

#         total_sum = 0
#         for item_type in item_types:
#             total = item_type_data[item_type]["qty"] * item_type_data[item_type]["rate"]
#             row.extend([item_type_data[item_type]["qty"], item_type_data[item_type]["rate"], total])
#             total_sum += total

#         row.append(total_sum / 1000)
#         data.append(row)

#     return columns, data


# def get_sales_invoices(filters):
#     conditions = ""

#     if filters.get("from_date"):
#         conditions += f" AND si.posting_date >= '{filters.get('from_date')}'"

#     if filters.get("to_date"):
#         conditions += f" AND si.posting_date <= '{filters.get('to_date')}'"

#     if filters.get("company"):
#         conditions += f" AND si.company = '{filters.get('company')}'"

#     if filters.get("customer"):
#         conditions += f" AND si.customer = '{filters.get('customer')}'"

#     sales_invoices = frappe.db.sql(
#         f"""
#         SELECT
#             si.name as invoice_id, si.company, si.customer, si.customer_name, si.grand_total, 
#             sii.item_type, sii.qty, sii.rate
#         FROM
#             `tabSales Invoice` si
#         LEFT JOIN
#             `tabSales Invoice Item` sii ON si.name = sii.parent
#         WHERE
#             si.docstatus = 1 {conditions}
#         """,
#         as_dict=True,
#     )

#     grouped_invoices = {}
#     for invoice in sales_invoices:
#         invoice_id = invoice.pop("invoice_id")
#         if invoice_id not in grouped_invoices:
#             grouped_invoices[invoice_id] = {"items": [], **invoice}
#         grouped_invoices[invoice_id]["items"].append(invoice)

#     return list(grouped_invoices.values())


# def get_filters():
#     return [
#         _("Posting Date") + ":Date",
#         _("Company") + ":Link/Company",
#         _("Customer") + ":Link/Customer"
#     ]





def get_sales_invoices(filters):
    conditions = ""

    if filters.get("from_date"):
        conditions += f" AND si.posting_date >= '{filters.get('from_date')}'"

    if filters.get("to_date"):
        conditions += f" AND si.posting_date <= '{filters.get('to_date')}'"

    if filters.get("company"):
        conditions += f" AND si.company = '{filters.get('company')}'"

    if filters.get("customer"):
        conditions += f" AND si.customer = '{filters.get('customer')}'"

    # Fetch data including item details
    sales_invoices = frappe.db.sql(
        f"""
        SELECT
            si.name as invoice_id, si.company, si.customer, si.customer_name, si.grand_total, 
            sii.item_type, sii.qty, sii.rate
        FROM
            `tabSales Invoice` si
        LEFT JOIN
            `tabSales Invoice Item` sii ON si.name = sii.parent
        WHERE
            si.docstatus = 1 {conditions}
        """,
        as_dict=True,
    )

    # Group items by parent invoice
    grouped_invoices = {}
    for invoice in sales_invoices:
        invoice_id = invoice.pop("invoice_id")
        if invoice_id not in grouped_invoices:
            grouped_invoices[invoice_id] = {"items": [], **invoice}
        grouped_invoices[invoice_id]["items"].append(invoice)

    return list(grouped_invoices.values())

def get_filters():
    return [
        _("Posting Date") + ":Date",
        _("Company") + ":Link/Company",
        _("Customer") + ":Link/Customer"
    ]






# import frappe
# from frappe import _

# def execute(filters=None):
#     columns = [
#         _("Company") + ":Link/Company:120",
#         _("Customer") + ":Link/Customer:120",
#         _("Customer Name") + ":Data:120",
#         _("Grand Total") + ":Currency:120",
#     ]

#     item_types = ["Commercial", "Fiber Domestic", "Domestic", "Regular"]

#     for item_type in item_types:
#         columns.append(_(item_type) + ":Float:120")
#         columns.append(_(item_type + " Rate") + ":Currency:120")

#     data = []

#     sales_invoices = get_sales_invoices(filters)

#     for invoice in sales_invoices:
#         row = [
#             invoice.get("company"),
#             invoice.get("customer"),
#             invoice.get("customer_name"),
#             invoice.get("grand_total"),
#         ]

#         item_type_data = {item_type: {"qty": 0, "rate": 0} for item_type in item_types}

#         # Process items for the current invoice
#         for item in sales_invoices[invoice]:
#             item_type = item.get("item_type")
#             if item_type in item_types:
#                 item_type_data[item_type]["qty"] += item.get("qty")
#                 item_type_data[item_type]["rate"] = item.get("rate")

#         for item_type in item_types:
#             row.append(item_type_data[item_type]["qty"])
#             row.append(item_type_data[item_type]["rate"])

#         data.append(row)

#     return columns, data

# def get_sales_invoices(filters):
#     conditions = ""

#     if filters.get("from_date"):
#         conditions += f" AND si.posting_date >= '{filters.get('from_date')}'"

#     if filters.get("to_date"):
#         conditions += f" AND si.posting_date <= '{filters.get('to_date')}'"

#     if filters.get("company"):
#         conditions += f" AND si.company = '{filters.get('company')}'"

#     if filters.get("customer"):
#         conditions += f" AND si.customer = '{filters.get('customer')}'"

#     # Fetch data including item details
#     sales_invoices = frappe.db.sql(
#         f"""
#         SELECT
#             si.name, si.company, si.customer, si.customer_name, si.grand_total, 
#             sii.item_type, sii.qty, sii.rate
#         FROM
#             `tabSales Invoice` si
#         LEFT JOIN
#             `tabSales Invoice Item` sii ON si.name = sii.parent
#         WHERE
#             si.docstatus = 1 {conditions}
#         """,
#         as_dict=True,
#     )

#     # Group items by parent invoice
#     grouped_invoices = {}
#     for invoice in sales_invoices:
#         if invoice["name"] not in grouped_invoices:
#             grouped_invoices[invoice["name"]] = []
#         grouped_invoices[invoice["name"]].append(invoice)

#     return grouped_invoices

# def get_filters():
#     return [
#         _("Posting Date") + ":Date",
#         _("Company") + ":Link/Company",
#         _("Customer") + ":Link/Customer"
#     ]





# import frappe
# from frappe import _

# # Define the script report
# def execute(filters=None):
#     columns = [
#         _("Company") + ":Link/Company:120",
# 		_("Customer") + ":Link/Customer:120",
#         _("Customer Name") + ":Data:120",
#         _("Item Type") + ":Data:120",
# 		_("Qty") + ":Float:120",
#         _("Rate") + ":Currency:120",
# 		_("Grand Total") + ":Currency:120",
#     ]

#     data = []

#     # Fetch data from Purchase Invoice based on filters
#     sales_invoices = get_sales_invoices(filters)

#     # Process Purchase Invoices data
#     for invoice in sales_invoices:
#         row = [
#             invoice.get("company"),
#             invoice.get("customer"),
#             invoice.get("customer_name"),
# 			invoice.get("item_type"),
#             invoice.get("qty"),
# 			invoice.get("rate"),
# 			invoice.get("grand_total"),
#         ]
#         data.append(row)

#     return columns, data

# def get_filters():
#     return [
#         _("Posting Date") + ":Date",
#         _("Company") + ":Link/Company",
#         _("Customer") + ":Link/Customer"
#     ]

# def get_sales_invoices(filters):
#     conditions = ""

#     if filters.get("from_date"):
#         conditions += f" AND si.posting_date >= '{filters.get('from_date')}'"

#     if filters.get("to_date"):
#         conditions += f" AND si.posting_date <= '{filters.get('to_date')}'"

#     if filters.get("company"):
#         conditions += f" AND si.company = '{filters.get('company')}'"

#     if filters.get("customer"):
#         conditions += f" AND si.customer = '{filters.get('customer')}'"

#     return frappe.db.sql(
#         f"""
#         SELECT
#             si.posting_date, si.customer, si.customer_name, si.company, sii.item_type, sii.qty, sii.rate, 
#             si.grand_total 
#         FROM
#             `tabSales Invoice` si
#         LEFT JOIN
#             `tabSales Invoice Item` sii ON si.name = sii.parent
#         WHERE
#             si.docstatus = 1 {conditions}
#         GROUP BY
#             si.customer    
#         """,
#         as_dict=True,
#     )




# import frappe
# from frappe import _

# # Define the script report
# def execute(filters=None):
#     columns = get_columns()
#     data = []

#     # Fetch data from Sales Invoice and Sales Invoice Item based on filters
#     sales_invoices = get_sales_invoices(filters)

#     # Group sales invoice items by customer
#     sales_data = {}
#     for invoice in sales_invoices:
#         customer = invoice.get("customer")
#         item_type = invoice.get("item_type")
#         qty = invoice.get("qty")

#         if customer not in sales_data:
#             sales_data[customer] = {}

#         # Adjust item types
#         adjusted_item_type = adjust_item_type(item_type)

#         if adjusted_item_type not in sales_data[customer]:
#             sales_data[customer][adjusted_item_type] = qty
#         else:
#             sales_data[customer][adjusted_item_type] += qty

#     # Process sales data and append to report
#     for customer, item_types in sales_data.items():
#         row = [
#             _("Sales Invoice"),
#             "",  # Posting Date, not used in this report
#             "",  # Company, not used in this report
#             customer,
#             "",  # Customer Name, not used in this report
#         ]
#         for item_type, qty in item_types.items():
#             row.extend([item_type, qty])
#         data.append(row)

#     return columns, data

# def get_sales_invoices(filters):
#     conditions = ""

#     if filters.get("from_date"):
#         conditions += f" AND si.posting_date >= '{filters.get('from_date')}'"

#     if filters.get("to_date"):
#         conditions += f" AND si.posting_date <= '{filters.get('to_date')}'"

#     return frappe.db.sql(
#         f"""
#         SELECT
#             si.customer, sii.item_type, SUM(sii.qty) as qty
#         FROM
#             `tabSales Invoice` si
#         INNER JOIN
#             `tabSales Invoice Item` sii ON si.name = sii.parent
#         WHERE
#             si.docstatus = 1 {conditions}
#         GROUP BY
#             si.customer, sii.item_type
#         """,
#         as_dict=True,
#     )

# def get_columns():
#     """return columns"""
#     columns = [
#         {"label": _("Document Type"), "fieldname": "doc_type", "width": 120},
#         {"label": _("Posting Date"), "fieldname": "posting_date", "fieldtype": "Date", "width": 120},
#         {"label": _("Company"), "fieldname": "company", "fieldtype": "Link", "options": "Company", "width": 120},
#         {"label": _("Customer"), "fieldname": "customer", "fieldtype": "Link", "options": "Customer", "width": 120},
#         {"label": _("Customer Name"), "fieldname": "customer_name", "fieldtype": "Data", "width": 120},
#         {"label": _("Commercial"), "fieldname": "commercial", "fieldtype": "Float", "width": 100},
#         {"label": _("Regular"), "fieldname": "regular", "fieldtype": "Float", "width": 100},
#         {"label": _("Fiber"), "fieldname": "fiber", "fieldtype": "Float", "width": 100},
#         {"label": _("Domestic"), "fieldname": "domestic", "fieldtype": "Float", "width": 100},
#     ]
#     return columns

# def adjust_item_type(item_type):
#     """Adjust item type values"""
#     if item_type == "Fiber Domestic":
#         return "Fiber"
#     else:
#         return item_type



# # import frappe
# # from frappe import _

# # # Define the script report
# # def execute(filters=None):
# #     columns = [
# #         _("Document Type") + ":Data:120",
# #         _("Posting Date") + ":Date:120",
# #         _("Company") + ":Link/Company:120",
# #         _("Supplier/Customer") + ":Dynamic Link/Supplier:120",
# #         _("Item") + ":Link/Item:120",
# #         _("Qty") + ":Float:120",
# #         _("Total Amount") + ":Currency:120",
# #     ]

# #     data = []

# #     # Fetch data from Purchase Invoice based on filters
# #     purchase_invoices = get_purchase_invoices(filters)

# #     # Process Purchase Invoices data
# #     for invoice in purchase_invoices:
# #         row = [
# #             _("Purchase Invoice"),
# #             invoice.get("posting_date"),
# #             invoice.get("company"),
# #             invoice.get("supplier"),
# #             "",
# #             "",
# #             invoice.get("total"),
# #         ]
# #         data.append(row)

# #     # Fetch data from Sales Invoice based on filters
# #     sales_invoices = get_sales_invoices(filters)

# #     # Process Sales Invoices data
# #     for invoice in sales_invoices:
# #         for item in invoice.get("items"):
# #             row = [
# #                 _("Sales Invoice"),
# #                 invoice.get("posting_date"),
# #                 invoice.get("company"),
# #                 invoice.get("customer"),
# #                 item.get("item_code"),
# #                 item.get("qty"),
# #                 invoice.get("total_amount"),
# #             ]
# #             data.append(row)

# #     return columns, data

# # def get_purchase_invoices(filters):
# #     conditions = ""

# #     if filters.get("from_date"):
# #         conditions += f" AND posting_date >= '{filters.get('from_date')}'"

# #     if filters.get("to_date"):
# #         conditions += f" AND posting_date <= '{filters.get('to_date')}'"

# #     if filters.get("company"):
# #         conditions += f" AND company = '{filters.get('company')}'"

# #     if filters.get("supplier"):
# #         conditions += f" AND supplier = '{filters.get('supplier')}'"

# #     return frappe.db.sql(
# #         f"""
# #         SELECT
# #             posting_date, company, supplier, SUM(grand_total) as total
# #         FROM
# #             `tabPurchase Invoice`
# #         WHERE
# #             docstatus = 1 {conditions}
# #         GROUP BY
# #             posting_date, company, supplier
# #         """,
# #         as_dict=True,
# #     )

# # def get_sales_invoices(filters):
# #     conditions = ""

# #     if filters.get("from_date"):
# #         conditions += f" AND posting_date >= '{filters.get('from_date')}'"

# #     if filters.get("to_date"):
# #         conditions += f" AND posting_date <= '{filters.get('to_date')}'"

# #     if filters.get("company"):
# #         conditions += f" AND company = '{filters.get('company')}'"

# #     if filters.get("customer"):
# #         conditions += f" AND customer = '{filters.get('customer')}'"

# #     return frappe.db.sql(
# #         f"""
# #         SELECT
# #             posting_date, company, customer, total_amount
# #         FROM
# #             `tabSales Invoice`
# #         WHERE
# #             docstatus = 1 {conditions}
# #         """,
# #         as_dict=True,
# #     )

# # Define get_filters and get_date as per your requirement



# # # import frappe


# # import frappe
# # from frappe import _

# # # Define the script report
# # def execute(filters=None):
# #     columns = [
# #         _("Posting Date") + ":Date:120",
# #         _("Company") + ":Link/Company:120",
# #         _("Supplier") + ":Link/Supplier:120",
# #         _("Total") + ":Currency:120",
# #     ]

# #     data = []

# #     # Fetch data from Purchase Invoice based on filters
# #     purchase_invoices = get_purchase_invoices(filters)

# #     # Process Purchase Invoices data
# #     for invoice in purchase_invoices:
# #         row = [
# #             invoice.get("posting_date"),
# #             invoice.get("company"),
# #             invoice.get("supplier"),
# #             invoice.get("total"),
# #         ]
# #         data.append(row)

# #     return columns, data

# # def get_filters():
# #     return [
# #         _("Posting Date") + ":Date",
# #         _("Company") + ":Link/Company",
# #         _("Supplier") + ":Link/Supplier"
# #     ]

# # def get_purchase_invoices(filters):
# #     conditions = ""

# #     if filters.get("from_date"):
# #         conditions += f" AND posting_date >= '{filters.get('from_date')}'"

# #     if filters.get("to_date"):
# #         conditions += f" AND posting_date <= '{filters.get('to_date')}'"

# #     if filters.get("company"):
# #         conditions += f" AND company = '{filters.get('company')}'"

# #     if filters.get("supplier"):
# #         conditions += f" AND supplier = '{filters.get('supplier')}'"

# #     return frappe.db.sql(
# #         f"""
# #         SELECT
# #             posting_date, company, supplier, SUM(grand_total) as total
# #         FROM
# #             `tabPurchase Invoice`
# #         WHERE
# #             docstatus = 1 {conditions}
# #         GROUP BY
# #             posting_date, company, supplier
# #         """,
# #         as_dict=True,
# #     )

# # def get_date(date_str):
# #     from datetime import datetime
# #     return datetime.strptime(date_str, '%Y-%m-%d').date()




# import datetime
# from collections import OrderedDict
# from typing import Dict, List, Tuple, Union

# import frappe
# from frappe import _
# from frappe.utils import date_diff

# from erpnext.accounts.report.general_ledger.general_ledger import get_gl_entries

# Filters = frappe._dict
# Row = frappe._dict
# Data = List[Row]
# Columns = List[Dict[str, str]]
# DateTime = Union[datetime.date, datetime.datetime]
# FilteredEntries = List[Dict[str, Union[str, float, DateTime, None]]]
# ItemGroupsDict = Dict[Tuple[int, int], Dict[str, Union[str, int]]]
# SVDList = List[frappe._dict]


# def execute(filters: Filters) -> Tuple[Columns, Data]:
#     update_filters_with_account(filters)
#     validate_filters(filters)
    
#     all_item_types = frappe.get_list(
#         "Item", fields=["name", "item_type"]
#     )
    
#     columns = get_columns()
#     data = get_data(filters, all_item_types)
    
#     for item_type in all_item_types:
#         columns.append({
#             "label": _(item_type["item_type"]),
#             "fieldname": item_type["name"],
#             "fieldtype": "Currency", "width": "200"
#         })
    
#     return columns, data


# def get_data(filters: Filters, all_item_types: list) -> Data:
#     filtered_entries = get_filtered_entries(filters)
#     svd_list = get_stock_value_difference_list(filtered_entries)
#     leveled_dict = get_leveled_dict(all_item_types)  # Pass all_item_types instead of all_warehouses
    
#     assign_self_values(leveled_dict, svd_list)
#     assign_agg_values(leveled_dict)

#     data = []
#     for item in leveled_dict.items():
#         i = item[1]
#         if i["agg_value"] == 0:
#             continue
#         row = get_row(i["name"], i["agg_value"], i["is_group"], i["level"])
#         for item_type in i["item_types"]:  # Iterate over item_types instead of warehouses
#             row.update({item_type: i["item_types"][item_type]["agg_value"]})
        
#         data.append(row)
#         if i["self_value"] < i["agg_value"] and i["self_value"] > 0:
#             srow = get_row(i["name"], i["self_value"], 0, i["level"] + 1)
#             for item_type in i["item_types"]:  # Iterate over item_types instead of warehouses
#                 srow.update({item_type: i["item_types"][item_type]["self_value"]})
            
#             data.append(srow)
    
#     return data


# def get_leveled_dict(all_item_types: list) -> OrderedDict:
#     item_groups_dict = get_item_groups_dict()
#     lr_list = sorted(item_groups_dict, key=lambda x: int(x[0]))
#     leveled_dict = OrderedDict()
#     current_level = 0
#     nesting_r = []
#     for l, r in lr_list:
#         while current_level > 0 and nesting_r[-1] < l:
#             nesting_r.pop()
#             current_level -= 1

#         leveled_dict[(l, r)] = {
#             "level": current_level,
#             "name": item_groups_dict[(l, r)]["name"],
#             "is_group": item_groups_dict[(l, r)]["is_group"],
#             "item_types": {}  # Initialize item_types dictionary
#         }

#         if int(r) - int(l) > 1:
#             current_level += 1
#             nesting_r.append(r)
    
#     return leveled_dict


# def assign_self_values(leveled_dict: OrderedDict, svd_list: SVDList) -> None:
#     key_dict = {v["name"]: k for k, v in leveled_dict.items()}
#     for item in svd_list:
#         key = key_dict[item.get("item_group")]
#         leveled_dict[key]["self_value"] += -item.get("stock_value_difference")
#         it_key = item.get("item_type")
#         leveled_dict[key]["item_types"][it_key]["self_value"] += -item.get("stock_value_difference")


# def assign_agg_values(leveled_dict: OrderedDict) -> None:
#     keys = list(leveled_dict.keys())[::-1]
#     prev_level = leveled_dict[keys[-1]]["level"]
#     accu = [0]
#     waccu = {}
#     for k in keys[:-1]:
#         curr_level = leveled_dict[k]["level"]
#         if curr_level == prev_level:
#             accu[-1] += leveled_dict[k]["self_value"]
#             leveled_dict[k]["agg_value"] = leveled_dict[k]["self_value"]
#             for it in leveled_dict[k]["item_types"]:
#                 if not waccu.get(it):
#                     waccu.update({it: [0]})
#                 if leveled_dict[k].get("item_types"):
#                     waccu[it][-1] += leveled_dict[k]["item_types"][it]["self_value"]
#                     leveled_dict[k]["item_types"][it]["agg_value"] = leveled_dict[k]["item_types"][it]["self_value"]

#         elif curr_level > prev_level:
#             accu.append(leveled_dict[k]["self_value"])
#             leveled_dict[k]["agg_value"] = accu[-1]
#             for w in leveled_dict[k]["item_types"]:
#                 if not waccu.get(w):
#                     waccu.update({w: [0]})
#                 if leveled_dict[k].get("item_types"):
#                     waccu[w].append(leveled_dict[k]["item_types"][w]["self_value"])
#                     leveled_dict[k]["item_types"][w]["agg_value"] = waccu[w][-1]

#         elif curr_level < prev_level:
#             accu[-1] += leveled_dict[k]["self_value"]
#             leveled_dict[k]["agg_value"] = accu[-1]
#             for w in leveled_dict[k]["item_types"]:
#                 if not waccu.get(w):
#                     waccu.update({w: [0]})
#                 if leveled_dict[k].get("item_types"):
#                     waccu[w][-1] += leveled_dict[k]["item_types"][w]["self_value"]
#                     leveled_dict[k]["item_types"][w]["agg_value"] = waccu[w][-1]

#         prev_level = curr_level

#     # root node
#     rk = keys[-1]
#     leveled_dict[rk]["agg_value"] = sum(accu) + leveled_dict[rk]["self_value"]
#     for w in leveled_dict[rk]["item_types"]:
#         if not waccu.get(w):
#             waccu.update({w: [0]})
#         leveled_dict[rk]["item_types"][w]["agg_value"] = sum(waccu[w]) + leveled_dict[rk]["item_types"][w]["self_value"]


# def get_row(name: str, value: float, is_bold: int, indent: int) -> Row:
#     item_group = name
#     if is_bold:
#         item_group = frappe.bold(item_group)
#     return frappe._dict(item_group=item_group, cogs_debit=value, indent=indent)


# def assign_item_groups_to_svd_list(svd_list: SVDList) -> None:
#     ig_map = get_item_groups_map(svd_list)
#     for item in svd_list:
#         item.item_group = ig_map[item.get("item_code")]


# def get_item_groups_map(svd_list: SVDList) -> Dict[str, str]:
#     item_codes = set(i["item_code"] for i in svd_list)
#     ig_list = frappe.get_list(
#         "Item", fields=["item_code", "item_group"], filters=[("item_code", "in", item_codes)]
#     )
#     return {i["item_code"]: i["item_group"] for i in ig_list}


# def get_item_groups_dict() -> ItemGroupsDict:
#     item_groups_list = frappe.get_all("Item Group", fields=("name", "is_group", "lft", "rgt"))
#     return {
#         (i["lft"], i["rgt"]): {"name": i["name"], "is_group": i["is_group"]} for i in item_groups_list
#     }


# def update_leveled_dict(leveled_dict: OrderedDict, item_types_data: dict) -> None:
#     for k in leveled_dict:
#         wh = {}
#         wh.update(item_types_data)
#         leveled_dict[k].update({"self_value": 0, "agg_value": 0, "item_types": wh})
