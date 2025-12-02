# # # # Copyright (c) 2024, hammad and contributors
# # # # For license information, please see license.txt
# # # Copyright (c) 2024, hammad and contributors
# # # For license information, please see license.txt
import frappe
from frappe import _


def execute(filters=None):
    report_type = filters.get("report_type")

    if report_type == "Sales":
        # Execute sales report logic
        columns, data, report_summary = execute_sales_report(filters)
    elif report_type == "Purchase":
        # Execute purchase report logic
        columns, data, report_summary = execute_purchase_report(filters)
    else:
        return [], [], []

    return columns, data, report_summary

def execute_sales_report(filters):
    columns = [
        _("Company") + ":Link/Company:120",
        _("Customer") + ":Link/Customer:120",
        _("Customer Name") + ":Data:120",
        _("Grand Total") + ":Currency:120",
    ]

    item_types = ["Commercial", "Fiber Domestic", "Domestic", "Regular"]

    for item_type in item_types:
        columns.extend([
            _(item_type + " Qty (Cyl)") + ":Float:120",
            _(item_type + " Rate (Cyl)") + ":Currency:120",
            _(item_type + " Total") + ":Currency:120"
        ])

    columns.append(_("Total / 1000") + ":Currency:120")

    # Current day Working
    current_day_columns, current_day_data = get_sales_data(filters)

    # Previous day Working
    previous_day_filters = filters.copy()
    previous_day_filters["to_date"] = frappe.utils.add_days(filters.get("from_date"), -1)
    previous_day_filters["from_date"] = previous_day_filters["to_date"]
    previous_day_columns, previous_day_data = get_sales_data(previous_day_filters)

    
    previous_day_total_index = len(previous_day_columns) - 1  # Index of the "Total / 1000" column
    previous_day_total = sum(row[previous_day_total_index] for row in previous_day_data[1:]) if previous_day_data else 0

    
    heading_row_prev = ["<h5>" + _("Prev Total Sale") + "</h5>"] + [""] * (len(current_day_columns) - 2)
    heading_row_prev.append(previous_day_total)
    current_day_data.insert(0, heading_row_prev)

    # Total sale for today
    total_sale_today = sum(row[-1] for row in current_day_data[1:])

    # Today sales (Total Sale + Prev Total Sale)
    today_sales = (total_sale_today / 2) + previous_day_total

    # Today sales heading
    heading_row_today = ["<h5>" + _("Total Sales") + "</h5>"] + [""] * (len(current_day_columns) - 2)
    heading_row_today.append(today_sales)
    current_day_data.insert(0, heading_row_today)

    report_summary = [
        {"label": _("Today Sale"), "value": total_sale_today},
        {"label": _("Previous Sale"), "value": previous_day_total},
        {"label": _("Total Sales"), "value": today_sales}
    ]

    return current_day_columns, current_day_data, report_summary

def execute_purchase_report(filters):
    columns = [
        _("Supplier") + ":Link/Supplier:240",
        _("Supplier Name") + ":Data:240",
        _("Outstanding Amount") + ":Currency:240",
    ]

    data = get_purchase_data(filters)

    report_summary = [
        {"label": _("Total Suppliers"), "value": len(data)},
        {"label": _("Total Outstanding Amount"), "value": sum(row[2] for row in data)},
    ]

    return columns, data, report_summary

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
            _(item_type + " Qty (Cyl)") + ":Float:120",
            _(item_type + " Rate (Cyl)") + ":Currency:120",
            _(item_type + " Total") + ":Currency:120"
        ])

    columns.append(_("Sale (MT)") + ":Currency:120")

    data = []

    sales_invoices = get_sales_invoices(filters)

    total_sum_1000 = 0  

    for invoice in sales_invoices:
        row = [
            invoice.get("company"),
            invoice.get("customer"),
            invoice.get("customer_name"),
            invoice.get("grand_total")
        ]

        item_type_data = {item_type: {"item_qty": 0, "rate_per_kg": 0} for item_type in item_types}

        for item in invoice["items"]:
            item_type = item.get("item_type")
            if item_type in item_types:
                item_type_data[item_type]["item_qty"] += item.get("item_qty")
                item_type_data[item_type]["rate_per_kg"] = item.get("rate_per_kg")

        total_sum = 0
        for item_type in item_types:
            total = item_type_data[item_type]["item_qty"] * item_type_data[item_type]["rate_per_kg"]
            row.extend([item_type_data[item_type]["item_qty"], item_type_data[item_type]["rate_per_kg"], total])
            total_sum += total

        row.append(total_sum / 1000)
        data.append(row)

        total_sum_1000 += total_sum / 1000

    
    heading_row = ["<h5>" + _("Today Sale") + "</h5>"] + [""] * (len(columns) - 2)  # heading row
    heading_row.append(total_sum_1000)  
    data.insert(0, heading_row)

    return columns, data

def get_purchase_data(filters):
    conditions = ""

    if filters.get("from_date"):
        conditions += f" AND pi.posting_date >= '{filters.get('from_date')}'"

    if filters.get("to_date"):
        conditions += f" AND pi.posting_date <= '{filters.get('to_date')}'"

    if filters.get("company"):
        conditions += f" AND pi.company = '{filters.get('company')}'"

    purchase_invoices = frappe.db.sql(
        f"""
        SELECT
            pi.supplier, pi.supplier_name, SUM(pi.outstanding_amount) as outstanding_amount
        FROM
            `tabPurchase Invoice` pi
        LEFT JOIN
            `tabPurchase Invoice Item` pii ON pi.name = pii.parent
        WHERE
            pi.docstatus = 1 {conditions}
        GROUP BY
            pi.supplier
        """,
        as_dict=True,
    )

    data = []
    for invoice in purchase_invoices:
        data.append([invoice.get("supplier"), invoice.get("supplier_name"), invoice.get("outstanding_amount")])

    return data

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
            sii.item_type, sii.item_qty, sii.rate_per_kg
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
        _("Report Type") + ":Select:Sales\nPurchase",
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
#         columns.extend([
#             _(item_type + " Qty (Cyl)" ) + ":Float:120",
#             _(item_type + " Rate (Cyl)") + ":Currency:120",
#             _(item_type + " Total") + ":Currency:120"
#         ])

#     columns.append(_("Total / 1000") + ":Currency:120")

#     # Current day Working
#     current_day_columns, current_day_data = get_sales_data(filters)

#     # Previous day Working
#     previous_day_filters = filters.copy()
#     previous_day_filters["to_date"] = frappe.utils.add_days(filters.get("from_date"), -1)
#     previous_day_filters["from_date"] = previous_day_filters["to_date"]
#     previous_day_columns, previous_day_data = get_sales_data(previous_day_filters)

    
#     previous_day_total_index = len(previous_day_columns) - 1  # Index of the "Total / 1000" column
#     previous_day_total = sum(row[previous_day_total_index] for row in previous_day_data[1:]) if previous_day_data else 0

    
#     heading_row_prev = ["<h5>" + _("Prev Total Sale") + "</h5>"] + [""] * (len(current_day_columns) - 2)
#     heading_row_prev.append(previous_day_total)
#     current_day_data.insert(0, heading_row_prev)

#     # Total sale for today
#     total_sale_today = sum(row[-1] for row in current_day_data[1:])

#     # Today sales (Total Sale + Prev Total Sale)
#     today_sales = (total_sale_today / 2) + previous_day_total

#     # Today sales heading
#     heading_row_today = ["<h5>" + _("Total Sales") + "</h5>"] + [""] * (len(current_day_columns) - 2)
#     heading_row_today.append(today_sales)
#     current_day_data.insert(0, heading_row_today)

#     report_summary = [
#         {"label": _("Today Sale"), "value": total_sale_today},
#         {"label": _("Previous Sale"), "value": previous_day_total},
#         {"label": _("Total Sales"), "value": today_sales}
#     ]

#     return current_day_columns, current_day_data, report_summary

# def get_sales_data(filters):
#     columns = [
#         _("Company") + ":Link/Company:120",
#         _("Customer") + ":Link/Customer:120",
#         _("Customer Name") + ":Data:120",
#         _("Sale Amount (Rs.)") + ":Currency:120",
#     ]

#     item_types = ["Commercial", "Fiber Domestic", "Domestic", "Regular"]

#     for item_type in item_types:
#         columns.extend([
#             _(item_type + " Qty (Cyl)") + ":Float:120",
#             _(item_type + " Rate (Cyl)") + ":Currency:120",
#             _(item_type + " Total") + ":Currency:120"
#         ])

#     columns.append(_("Sale (MT)") + ":Currency:120")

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

#         item_type_data = {item_type: {"item_qty": 0, "rate_per_kg": 0} for item_type in item_types}

#         for item in invoice["items"]:
#             item_type = item.get("item_type")
#             if item_type in item_types:
#                 item_type_data[item_type]["item_qty"] += item.get("item_qty")
#                 item_type_data[item_type]["rate_per_kg"] = item.get("rate_per_kg")

#         total_sum = 0
#         for item_type in item_types:
#             total = item_type_data[item_type]["item_qty"] * item_type_data[item_type]["rate_per_kg"]
#             row.extend([item_type_data[item_type]["item_qty"], item_type_data[item_type]["rate_per_kg"], total])
#             total_sum += total

#         row.append(total_sum / 1000)
#         data.append(row)

#         total_sum_1000 += total_sum / 1000

    
#     heading_row = ["<h5>" + _("Today Sale") + "</h5>"] + [""] * (len(columns) - 2)  # heading row
#     heading_row.append(total_sum_1000)  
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
#             sii.item_type, sii.item_qty, sii.rate_per_kg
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
#             si.name as invoice_id, si.company, si.customer, si.customer_name, si.grand_total, 
#             sii.item_type, sii.item_qty, sii.rate_per_kg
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



