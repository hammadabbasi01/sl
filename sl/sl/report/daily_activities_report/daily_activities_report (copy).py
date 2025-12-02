

# This is my whole code for my report:


import frappe
from frappe import _
from console import console
from frappe.utils import add_days
from datetime import datetime, timedelta

def execute(filters=None):
    report_type = filters.get("report_type")

    if report_type == "Sales":
        # Execute sales report logic
        columns, data, report_summary = execute_sales_report(filters)
    elif report_type == "Purchase":
        # Execute purchase report logic
        columns, data, report_summary = execute_purchase_report(filters)
    elif report_type == "Stock":
        # Execute calculation report logic
        columns, data, report_summary = execute_calculation_report(filters)
    elif report_type == "Balances":
        # Execute balances report logic
        columns, data, report_summary = execute_balances_report(filters)
    else:
        return [], [], []

    return columns, data, report_summary



def execute_sales_report(filters):
    columns = [
        _("Company") + ":Link/Company:120",
        _("Customer") + ":Link/Customer:120",
        _("Customer Name") + ":Data:120",
        _("Total / 1000") + ":Currency:120",
        _("Grand Total") + ":Currency:120",
    ]

    item_types = ["Commercial", "Fiber Domestic", "Domestic", "Regular"]

    for item_type in item_types:
        columns.extend([
            _(item_type + " Qty (Cyl)") + ":Float:120",
            _(item_type + " Rate (Cyl)") + ":Currency:120",
            _(item_type + " Total") + ":Currency:120",
            _(item_type + " Qty (Kg)") + ":Float:120"  # Adding new column for Qty (Kg)
        ])

    # Current day Working
    current_day_columns, current_day_data = get_sales_data(filters)

    # Previous day Working
    previous_day_filters = filters.copy()
    previous_day_filters["to_date"] = frappe.utils.add_days(filters.get("from_date"), -1)
    previous_day_filters["from_date"] = previous_day_filters["to_date"]
    previous_day_columns, previous_day_data = get_sales_data(previous_day_filters)

    previous_day_total_index = len(previous_day_columns) - 1  # Index of the "Total / 1000" column
    previous_day_total = sum(row[previous_day_total_index] for row in previous_day_data[1:]) if previous_day_data else 0

    heading_row_prev = ["<h5>" + _("Previous Day Sale") + "</h5>"] + [""] * (len(current_day_columns) - 2)
    heading_row_prev.append(previous_day_total)
    current_day_data.insert(0, heading_row_prev)

    # Total sale for today
    total_sale_today = sum(row[-1] for row in current_day_data[1:])

    # Today sales (Total Sale + Prev Total Sale)
    today_sales = (total_sale_today / 2) + previous_day_total

    # Today sales heading
    heading_row_today = ["<h5 style='color: red;'>" + _("Total Sales") + "</h5>"] + [""] * (len(current_day_columns) - 2)
    heading_row_today.append(today_sales)
    current_day_data.insert(2, heading_row_today)

    today_sales_amount = sum(float(row[2]) if row[2] != '' else 0 for row in current_day_data[1:])  # Check for empty string

    # Today sales amount heading
    heading_row_sales_amount = ["<h5 style='color: blue;'>" + _("Today Sales Amount") + "</h5>"] + [""] * (len(current_day_columns) - 2)
    heading_row_sales_amount.append(today_sales_amount)
    current_day_data.insert(3, heading_row_sales_amount)
    average_sales = (today_sales_amount / (total_sale_today / 2)) / 84.745

    # Average sales heading
    heading_row_average = ["<h5 style='color: green'>" + _("Average") + "</h5>"] + [""] * (len(current_day_columns) - 2)
    heading_row_average.append(average_sales)
    current_day_data.insert(4, heading_row_average)
    # Domestic Total

    total_domestic_qty = sum(row[3] for row in current_day_data[1:] if isinstance(row[3], (int, float)))  # Assuming 'Domestic Qty (Cyl)' is at index 8
    heading_row_domestic_qty = ["<h5 style='color: purple;'>" + _("Total Domestic Qty") + "</h5>"] + [""] * (len(current_day_columns) - 2)
    heading_row_domestic_qty.append(total_domestic_qty)
    current_day_data.insert(5, heading_row_domestic_qty)

    # Fiber Domestic Total


    total_fbdomestic_qty = sum(row[7] for row in current_day_data[1:] if isinstance(row[7], (int, float)))  # Assuming 'Domestic Qty (Cyl)' is at index 8
    heading_row_fbdomestic_qty = ["<h5 style='color: black;'>" + _("Total Fiber Domestic Qty") + "</h5>"] + [""] * (len(current_day_columns) - 2)
    heading_row_fbdomestic_qty.append(total_fbdomestic_qty)
    current_day_data.insert(6, heading_row_fbdomestic_qty)

    # Commercial Total



    # There is only one absent_days field in salary slip what I want is it will calculate the total amount on the basis of 


    total_commercial_qty = sum(row[11] for row in current_day_data[1:] if isinstance(row[11], (int, float)))  # Assuming 'Domestic Qty (Cyl)' is at index 8
    heading_row_commercial_qty = ["<h5 style='color: black;'>" + _("Total Commercial Qty") + "</h5>"] + [""] * (len(current_day_columns) - 2)
    heading_row_commercial_qty.append(total_commercial_qty)
    current_day_data.insert(7, heading_row_commercial_qty)

    # Regular Total
    total_regular_qty = sum(row[15] for row in current_day_data[1:] if isinstance(row[15], (int, float)))  # Assuming 'Domestic Qty (Cyl)' is at index 8
    heading_row_regular_qty = ["<h5 style='color: black;'>" + _("Total Regular Qty") + "</h5>"] + [""] * (len(current_day_columns) - 2)
    heading_row_regular_qty.append(total_regular_qty)
    current_day_data.insert(8, heading_row_regular_qty)

    report_summary = [
        {"label": _("Today Sale"), "value": total_sale_today},
        {"label": _("Previous Sale"), "value": previous_day_total},
        {"label": _("Total Sales"), "value": today_sales}
    ]

    return current_day_columns, current_day_data, report_summary




# def execute_sales_report(filters):
#     columns = [
#         _("Company") + ":Link/Company:120",
#         _("Customer") + ":Link/Customer:120",
#         _("Customer Name") + ":Data:120",
#         _("Total / 1000") + ":Currency:120",
#         _("Grand Total") + ":Currency:120",
#     ]

#     item_types = ["Commercial", "Fiber Domestic", "Domestic", "Regular"]

#     for item_type in item_types:
#         columns.extend([
#             _(item_type + " Qty (Cyl)") + ":Float:120",
#             _(item_type + " Rate (Cyl)") + ":Currency:120",
#             _(item_type + " Total") + ":Currency:120"
#         ])

#     # columns.append(_("Total / 1000") + ":Currency:120")

#     # Current day Working
#     current_day_columns, current_day_data = get_sales_data(filters)

#     # Previous day Working
#     previous_day_filters = filters.copy()
#     previous_day_filters["to_date"] = frappe.utils.add_days(filters.get("from_date"), -1)
#     previous_day_filters["from_date"] = previous_day_filters["to_date"]
#     previous_day_columns, previous_day_data = get_sales_data(previous_day_filters)

#     previous_day_total_index = len(previous_day_columns) - 1  # Index of the "Total / 1000" column
#     previous_day_total = sum(row[previous_day_total_index] for row in previous_day_data[1:]) if previous_day_data else 0

#     heading_row_prev = ["<h5>" + _("Previous Day Sale") + "</h5>"] + [""] * (len(current_day_columns) - 2)
#     heading_row_prev.append(previous_day_total)
#     current_day_data.insert(0, heading_row_prev)

#     # Total sale for today
#     total_sale_today = sum(row[-1] for row in current_day_data[1:])

#     # Today sales (Total Sale + Prev Total Sale)
#     today_sales = (total_sale_today / 2) + previous_day_total

#     # Today sales heading
#     heading_row_today = ["<h5 style='color: red;'>" + _("Total Sales") + "</h5>"] + [""] * (len(current_day_columns) - 2)
#     heading_row_today.append(today_sales)
#     current_day_data.insert(2, heading_row_today)


#     today_sales_amount = sum(float(row[3]) if row[3] != '' else 0 for row in current_day_data[1:])  # Check for empty string

#     # Today sales amount heading
#     heading_row_sales_amount = ["<h5 style='color: blue;'>" + _("Today Sales Amount") + "</h5>"] + [""] * (len(current_day_columns) - 2)
#     heading_row_sales_amount.append(today_sales_amount)
#     current_day_data.insert(3, heading_row_sales_amount)
#     average_sales = (today_sales_amount / (total_sale_today / 2)) / 84.745

#     # Average sales heading
#     heading_row_average = ["<h5 style='color: green'>" + _("Average") + "</h5>"] + [""] * (len(current_day_columns) - 2)
#     heading_row_average.append(average_sales)
#     current_day_data.insert(4, heading_row_average)
#     # Domestic Total


#     total_domestic_qty = sum(row[3] for row in current_day_data[1:] if isinstance(row[3], (int, float)))  # Assuming 'Domestic Qty (Cyl)' is at index 8
#     heading_row_domestic_qty = ["<h5 style='color: purple;'>" + _("Total Domestic Qty") + "</h5>"] + [""] * (len(current_day_columns) - 2)
#     heading_row_domestic_qty.append(total_domestic_qty)
#     current_day_data.insert(5, heading_row_domestic_qty)

#     report_summary = [
#         {"label": _("Today Sale"), "value": total_sale_today},
#         {"label": _("Previous Sale"), "value": previous_day_total},
#         {"label": _("Total Sales"), "value": today_sales}
#     ]

#     return current_day_columns, current_day_data, report_summary


def execute_purchase_report(filters):
    columns = [
        _("Supplier Name") + ":Link/Supplier:240",
        # _("Supplier Name") + ":Data:240",
        _("Supplier Balance") + ":Currency:240",
        _("Invoice Amount") + ":Currency:240",
        _("Payment Amount") + ":Currency:240",
        _("Party Outstanding") + ":Currency:240",
        
    ]

    data = get_purchase_data(filters)

    report_summary = [
        {"label": _("Total Suppliers"), "value": len(data)},
        {"label": _("Total Outstanding Amount"), "value": sum(row[2] for row in data)},
    ]

   
    return columns, data, report_summary

def execute_balances_report(filters):
    columns = [
        _("Summarize Total") + ":Data:240",
        _("Amount") + ":Currency:240",
    ]
    data = []
    previous_supplier_amount = get_previous_supplier_amount(filters)
    previous_supplier_row = ["<span style='font-size: 16px;'>Previous Supplier Balances</span>", previous_supplier_amount]
    data.append(previous_supplier_row)

    total_supplier_purchases = get_total_supplier_purchases(filters)

    # Add additional row for Total Supplier Purchases with font size
    supplier_purchases_row = ["<span style='font-size: 16px;'>Total Supplier Purchases</span>", total_supplier_purchases]
    data.append(supplier_purchases_row)
    # Fetch debit amount from GL Entry for Creditors - SL
    debit_amount = get_creditors_debit_amount(filters)

    # Add additional row for Payment with font size
    payment_row = ["<span style='font-size: 16px;'>Total Payments Supplier</span>", debit_amount]
    data.append(payment_row)


    # Calculate Total Supplier Balance
    if total_supplier_purchases is not None and debit_amount is not None:
        # Calculate Total Supplier Balance
        total_supplier_balance = previous_supplier_amount + total_supplier_purchases - debit_amount
        
        # Add additional row for Total Supplier Balance with font size
        supplier_balance_row = ["<span style='font-size: 16px; color: red;'>Total Supplier Balance</span>", total_supplier_balance]
        data.append(supplier_balance_row)

    # Calculate Previous Customer Balance
    previous_customer_amount = get_previous_customer_amount(filters)
    previous_customer_row = ["<span style='font-size: 16px;'>Previous Customer Balances</span>", previous_customer_amount]
    data.append(previous_customer_row)

    # Fetch total sales amount from Sales Invoice
    sales_amount_total = get_sales_amount_total(filters)

    # Add additional row for Sales Amount Total with font size
    sales_amount_row = ["<span style='font-size: 16px;'>Total Customer Sales</span>", sales_amount_total]
    data.append(sales_amount_row)

    credit_amount = get_debtors_credit_amount(filters)

    # Add additional row for Customer Payment Receive with font size
    customer_payment_row = ["<span style='font-size: 16px;'>Total Receipts Customer</span>", credit_amount]
    data.append(customer_payment_row)



    if sales_amount_total is not None and credit_amount is not None:
        # Calculate Total Supplier Balance
        total_customer_balance = previous_customer_amount + sales_amount_total - credit_amount
        
        # Add additional row for Total Supplier Balance with font size
        supplier_balance_row = ["<span style='font-size: 16px; color: green;'>Total Customer Balance</span>", total_customer_balance]
        data.append(supplier_balance_row)
    # Fetch total supplier purchases
    # total_supplier_purchases = get_total_supplier_purchases(filters)
    # # Fetch total payments to suppliers
    # debit_amount = get_creditors_debit_amount(filters)
    # # Fetch total customer sales
    # sales_amount_total = get_sales_amount_total
    # # Fetch total receipts from customers
    # credit_amount = get_debtors_credit_amount(filters)

    # data = [
    #     [_("Total Supplier Purchases"), total_supplier_purchases],
    #     [_("Total Payments Supplier"), debit_amount],
    #     [_("Total Customer Sales"), sales_amount_total],
    #     [_("Total Receipts Customer"), credit_amount]
    # ]

    report_summary = [
        {"label": _("Total Supplier Purchases"), "value": total_supplier_purchases},
        {"label": _("Total Payments Supplier"), "value": debit_amount},
        {"label": _("Total Customer Sales"), "value": sales_amount_total},
        {"label": _("Total Receipts Customer"), "value": credit_amount}
    ]

    return columns, data, report_summary



def get_total_supplier_purchases(filters):
    conditions = ""

    if filters.get("from_date"):
        conditions += f" AND pi.posting_date >= '{filters.get('from_date')}'"

    if filters.get("to_date"):
        conditions += f" AND pi.posting_date <= '{filters.get('to_date')}'"

    if filters.get("cost_center"):
        conditions += f" AND cost_center = '{filters.get('cost_center')}'"

    company = filters.get("company")

    # Query to fetch total outstanding amount from Purchase Invoice
    total_purchases_query = f"""
        SELECT SUM(pi.outstanding_amount) as total_outstanding_amount, pi.cost_center
        FROM `tabPurchase Invoice` pi
        WHERE pi.docstatus = 1 {conditions}
        {'AND pi.company = %s' if company else ''}
    """

    if company:
        total_supplier_purchases = frappe.db.sql(total_purchases_query, company, as_dict=True)[0].get('total_outstanding_amount', 0)
    else:
        total_supplier_purchases = frappe.db.sql(total_purchases_query, as_dict=True)[0].get('total_outstanding_amount', 0)

    return total_supplier_purchases


def get_sales_amount_total(filters):
    conditions = ""

    if filters.get("from_date"):
        conditions += f" AND posting_date >= '{filters.get('from_date')}'"

    if filters.get("to_date"):
        conditions += f" AND posting_date <= '{filters.get('to_date')}'"

    if filters.get("cost_center"):
        conditions += f" AND cost_center = '{filters.get('cost_center')}'"
    
    company = filters.get("company")

    # Query to fetch grand_total from Sales Invoice
    sales_amount_query = f"""
        SELECT SUM(grand_total) as sales_amount_total, cost_center
        FROM `tabSales Invoice`
        WHERE docstatus = 1 {conditions}
        {'AND company = %s' if company else ''}
    """

    if company:
        sales_amount_total = frappe.db.sql(sales_amount_query, company, as_dict=True)[0].get('sales_amount_total', 0)
    else:
        sales_amount_total = frappe.db.sql(sales_amount_query, as_dict=True)[0].get('sales_amount_total', 0)

    return sales_amount_total

def get_debtors_credit_amount(filters):
    conditions = ""

    if filters.get("from_date"):
        conditions += f" AND posting_date >= '{filters.get('from_date')}'"

    if filters.get("to_date"):
        conditions += f" AND posting_date <= '{filters.get('to_date')}'"

    if filters.get("cost_center"):
        conditions += f" AND cost_center = '{filters.get('cost_center')}'"

    company = filters.get("company")

    # Query to fetch debit_amount from GL Entry where account == 'Creditors - SL'
    gl_entry_query = f"""
        SELECT SUM(credit) as credit_amount, cost_center
        FROM `tabGL Entry`
        WHERE account = 'Debtors - SL' {conditions}
        {'AND company = %s' if company else ''}
    """

    if company:
        credit_amount = frappe.db.sql(gl_entry_query, company, as_dict=True)[0].get('credit_amount', 0)
    else:
        credit_amount = frappe.db.sql(gl_entry_query, as_dict=True)[0].get('credit_amount', 0)

    return credit_amount



def get_creditors_debit_amount(filters):
    conditions = ""

    if filters.get("from_date"):
        conditions += f" AND posting_date >= '{filters.get('from_date')}'"

    if filters.get("to_date"):
        conditions += f" AND posting_date <= '{filters.get('to_date')}'"
    
    if filters.get("cost_center"):
        conditions += f" AND cost_center = '{filters.get('cost_center')}'"

    company = filters.get("company")

    # Query to fetch debit_amount from GL Entry where account == 'Creditors - SL'
    gl_entry_query = f"""
        SELECT SUM(debit) as debit_amount, cost_center
        FROM `tabGL Entry`
        WHERE account = 'Creditors - SL' {conditions}
        {'AND company = %s' if company else ''}
    """

    if company:
        debit_amount = frappe.db.sql(gl_entry_query, company, as_dict=True)[0].get('debit_amount', 0)
    else:
        debit_amount = frappe.db.sql(gl_entry_query, as_dict=True)[0].get('debit_amount', 0)

    return debit_amount



# PREVIOUS DAY CUSTOMER TOTAL
def get_previous_customer_amount(filters):
    # Set from_date to a fixed value
    from_date = '2021-01-03'

    # Calculate to_date - 1 if a to_date is provided in filters
    if filters.get("to_date"):
        to_date = (datetime.strptime(filters.get("to_date"), "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
    else:
        to_date = None

    # Build conditions for the query
    conditions = f" AND posting_date >= '{from_date}'"
    
    if to_date:
        conditions += f" AND posting_date <= '{to_date}'"
    
    if filters.get("cost_center"):
        conditions += f" AND cost_center = '{filters.get('cost_center')}'"

    company = filters.get("company")

    # Query to fetch debit_amount from GL Entry where account == 'Creditors - SL'
    gl_entry_query = f"""
        SELECT (SUM(debit) - SUM(credit)) as customer_balance_amount, cost_center
        FROM `tabGL Entry`
        WHERE account = 'Debtors - SL' AND is_cancelled = 0 {conditions}
        {'AND company = %s' if company else ''}
    """

    if company:
        customer_amount = frappe.db.sql(gl_entry_query, company, as_dict=True)[0].get('customer_balance_amount', 0)
    else:
        customer_amount = frappe.db.sql(gl_entry_query, as_dict=True)[0].get('customer_balance_amount', 0)

    return customer_amount

def get_previous_supplier_amount(filters):
    # Set from_date to a fixed value
    from_date = '2021-01-03'

    # Calculate to_date - 1 if a to_date is provided in filters
    if filters.get("to_date"):
        to_date = (datetime.strptime(filters.get("to_date"), "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")
        console(to_date).log()
    else:
        to_date = None

    # Build conditions for the query
    conditions = f" AND posting_date >= '{from_date}'"
    
    if to_date:
        conditions += f" AND posting_date <= '{to_date}'"
    
    if filters.get("cost_center"):
        conditions += f" AND cost_center = '{filters.get('cost_center')}'"

    company = filters.get("company")

    # Query to fetch debit_amount from GL Entry where account == 'Creditors - SL'
    gl_entry_query = f"""
        SELECT (SUM(debit) - SUM(credit)) as supplier_balance_amount, cost_center
        FROM `tabGL Entry`
        WHERE account = 'Creditors - SL' AND is_cancelled = 0 {conditions}
        {'AND company = %s' if company else ''}
    """

    if company:
        supplier_amount = frappe.db.sql(gl_entry_query, company, as_dict=True)[0].get('supplier_balance_amount', 0)
    else:
        supplier_amount = frappe.db.sql(gl_entry_query, as_dict=True)[0].get('supplier_balance_amount', 0)

    return supplier_amount





# import frappe


def get_calculation_opening(filters):
    if not filters.get("from_date") or not filters.get("to_date"):
        frappe.throw("Please provide both from_date and to_date.")

    # Calculate the date -1 from the selected `to_date`
    selected_date = filters.get("to_date")
    query_date = add_days(selected_date, -1)

    # Define the item and warehouses to filter
    item_code = "LPG"
    warehouses = ["SMART GASESS - SL", "Stores - SL", "Smart JV / Sindh JV - SL", "Noor LPG - SL", "JVSS - SL"]

    total_qty = 0
    warehouse_values = []

    # Loop through each warehouse and fetch the latest Stock Ledger Entry
    for warehouse in warehouses:
        sle = frappe.db.sql("""
            SELECT qty_after_transaction
            FROM `tabStock Ledger Entry`
            WHERE
                item_code = %s
                AND warehouse = %s
                AND posting_date <= %s
            ORDER BY posting_date DESC, posting_time DESC, creation DESC
            LIMIT 1
        """, (item_code, warehouse, query_date), as_dict=True)

        # Check if an entry is found and add the qty_after_transaction to the total
        if sle:
            qty = sle[0].get("qty_after_transaction", 0)
            total_qty += qty
            warehouse_values.append({warehouse: qty})
            console(warehouse).log(f"Qty After Transaction for {warehouse}: {qty}")

        else:
            console(warehouse_values).log("All Warehouse Values:")

    return total_qty
  # or return None or raise an error based on your requirement
  # or you can return None or raise an error based on your requirement

# def get_calculation_opening(filters):
#     if not filters.get("from_date") or not filters.get("to_date"):
#         frappe.throw("Please provide both from_date and to_date.")

#     from_date = filters.get("from_date")
#     to_date = frappe.utils.add_days(filters.get("to_date"), -1)

#     warehouses = frappe.db.get_list("Warehouse", filters={"company": filters.get("company")}, pluck="name")
#     warehouse_list = ", ".join([f"'{wh}'" for wh in warehouses])

#     # SQL query with a subquery to find the latest entry per warehouse considering posting_date and posting_time
#     query = f"""
#         SELECT 
#             sle.warehouse, 
#             sle.qty_after_transaction
#         FROM 
#             `tabStock Ledger Entry` sle
#         WHERE 
#             sle.posting_date BETWEEN '{to_date}' AND '{to_date}'
#             AND sle.is_cancelled = 0
#             AND sle.warehouse IN ({warehouse_list})
#             AND (sle.posting_date, sle.posting_time) = (
#                 SELECT 
#                     sle_inner.posting_date,
#                     MAX(sle_inner.posting_time)
#                 FROM 
#                     `tabStock Ledger Entry` sle_inner
#                 WHERE 
#                     sle_inner.warehouse = sle.warehouse
#                     AND sle_inner.company = sle.company
#                     AND sle_inner.posting_date BETWEEN '{to_date}' AND '{to_date}'
#                     AND sle_inner.is_cancelled = 0
#                 GROUP BY sle_inner.posting_date
#                 ORDER BY sle_inner.posting_date DESC, sle_inner.posting_time DESC
#                 LIMIT 1
#             )
#             AND sle.name = (
#                 SELECT 
#                     MAX(sle_inner.name)
#                 FROM 
#                     `tabStock Ledger Entry` sle_inner
#                 WHERE 
#                     sle_inner.warehouse = sle.warehouse
#                     AND sle_inner.company = sle.company
#                     AND sle_inner.posting_date = sle.posting_date
#                     AND sle_inner.posting_time = sle.posting_time
#                     AND sle_inner.is_cancelled = 0
#             )
#     """

#     sles_query = frappe.db.sql(query, as_dict=True, debug=True)

#     # Sum the qty_after_transaction values from the latest entries for each warehouse
#     opening_stock = 0
#     for sle in sles_query:
#         warehouse = sle.get("warehouse")
#         qty_after_transaction = sle.get("qty_after_transaction", 0)
#         print(f"Warehouse: {warehouse}, qty_after_transaction: {qty_after_transaction}")
#         opening_stock += qty_after_transaction

#     return round(opening_stock, 3)

# def get_calculation_opening(filters):
#     if not filters.get("from_date") or not filters.get("to_date"):
#         frappe.throw("Please provide both from_date and to_date.")

#     from_date = filters.get("from_date")
#     to_date = frappe.utils.add_days(filters.get("to_date"), -1)

#     warehouses = frappe.db.get_list("Warehouse", filters={"company": filters.get("company")}, pluck="name")
#     warehouse_list = ", ".join([f"'{wh}'" for wh in warehouses])
    
#     # SQL query with a subquery to find the latest entry per warehouse
#     query = f"""
#         SELECT 
#             sle.warehouse, 
#             sle.qty_after_transaction
#         FROM 
#             `tabStock Ledger Entry` sle
#         WHERE 
#             sle.posting_date BETWEEN '{from_date}' AND '{to_date}'
#             AND sle.is_cancelled = 0
#             AND sle.warehouse IN ({warehouse_list})
#             AND sle.posting_date = (
#                 SELECT 
#                     MAX(sle_inner.posting_date)
#                 FROM 
#                     `tabStock Ledger Entry` sle_inner
#                 WHERE 
#                     sle_inner.warehouse = sle.warehouse
#                     AND sle_inner.company = sle.company
#                     AND sle_inner.posting_date BETWEEN '{from_date}' AND '{to_date}'
#                     AND sle_inner.is_cancelled = 0
#             )
#             AND sle.name = (
#                 SELECT 
#                     MAX(sle_inner.name)
#                 FROM 
#                     `tabStock Ledger Entry` sle_inner
#                 WHERE 
#                     sle_inner.warehouse = sle.warehouse
#                     AND sle_inner.company = sle.company
#                     AND sle_inner.posting_date = sle.posting_date
#                     AND sle_inner.is_cancelled = 0
#             )
#     """

#     sles_query = frappe.db.sql(query, as_dict=True, debug=True)

#     # Sum the qty_after_transaction values from the latest entries for each warehouse
#     opening_stock = 0
#     for sle in sles_query:
#         warehouse = sle.get("warehouse")
#         qty_after_transaction = sle.get("qty_after_transaction", 0)
#         print(f"Warehouse: {warehouse}, qty_after_transaction: {qty_after_transaction}")
#         opening_stock += qty_after_transaction

#     return round(opening_stock, 2)





def execute_calculation_report(filters):
    columns = [
        _("Opening") + ":Data:120",
        _("Kanta Weight") + ":Data:120",
        _("Total") + ":Currency:120",
    ]

    opening_stock = get_calculation_opening(filters)
    data = get_calculation_data(filters)

    kanta_weight = sum(data)  # Summing up the Kanta Weight values
    kanta_weight = kanta_weight / 1000
    line_loss_value = ((kanta_weight * 0.25) / 100)  # Calculating Line Loss value
    received_weight = kanta_weight - line_loss_value  # Calculating Received Weight

    # Calculate Total
    total = received_weight + opening_stock

    # Format values to show up to 3 decimal places
    kanta_weight_str = f"{kanta_weight:.3f}"
    line_loss_value_str = f"{line_loss_value:.3f}"
    received_weight_str = f"{received_weight:.3f}"
    total_str = f"{total:.3f}"

    report_summary = [
        {"label": _("Opening"), "value": opening_stock},
        {"label": _("Total Kanta Weight"), "value": kanta_weight},
        {"label": _("Line Loss"), "value": line_loss_value_str},
        {"label": _("Received Weight"), "value": received_weight_str},
        {"label": _("TOTAL"), "value": total_str},  # Add TOTAL row to the report summary
    ]

    return columns, [
        ["Opening", opening_stock, None],
        ["Kanta Weight", kanta_weight_str, None],
        ["Line Loss", line_loss_value_str, None],
        ["Received Weight", received_weight_str, None],
        ["TOTAL", total_str, None],  # Add TOTAL row to the data
    ], report_summary




def get_sales_data(filters):
    # Mapping of full item type names to abbreviated forms
    item_type_abbreviations = {
        "Domestic": "DM",
        "Fiber Domestic": "FD",
        "Commercial": "CM",
        "Regular": "RG"
    }

    columns = [
        _("Company") + ":Link/Company:170",
        _("Customer") + ":Link/Customer:120",
        _("Sale Amount (Rs.)") + ":Currency:120",
    ]

    item_types = ["Domestic", "Fiber Domestic", "Commercial", "Regular"]

    for item_type in item_types:
        abbreviated_name = item_type_abbreviations.get(item_type, item_type)  # Get abbreviation or use full name if not found
        columns.extend([
            _(abbreviated_name + " Qty (Cyl)") + ":Float:50",
            _(abbreviated_name + " Rate (Cyl)") + ":Currency:120",
            _(abbreviated_name + " Total") + ":Currency:120",
            _(abbreviated_name + " Qty (Kg)") + ":Float:120"  # Adding new column for Qty (Kg)
        ])

    columns.extend([
        _("Sale Qty (Cyl)") + ":Float:60",  # New column for total quantity across all item types
        _("Sale Qty (Kg)") + ":Float:60",
        _("Sale Qty (MT)") + ":Float:60"
    ])

    data = []

    sales_invoices = get_sales_invoices(filters)

    total_sum_1000 = 0

    for invoice in sales_invoices:
        row = [
            invoice.get("company"),
            invoice.get("customer"),
            invoice.get("grand_total")
        ]

        item_type_data = {item_type: {"item_qty": 0, "rate_per_kg": 0, "qty_kg": 0, "qty": 0} for item_type in item_types}

        cyl_qty_total = 0  # Total quantity across all item types
        kg_qty_total = 0

        for item in invoice["items"]:
            item_type = item.get("item_type")
            if item_type in item_types:
                item_qty = item.get("item_qty")
                qty_kg = item.get("qty") or 0  # Fetching qty (Kg) data and handling None
                item_type_data[item_type]["item_qty"] += item_qty
                item_type_data[item_type]["qty_kg"] += qty_kg
                item_type_data[item_type]["rate_per_kg"] = item.get("rate_per_kg")
                cyl_qty_total += item_qty  # Add item quantity to the total
                kg_qty_total += qty_kg

        for item_type in item_types:
            abbreviated_name = item_type_abbreviations.get(item_type, item_type)  # Get abbreviation or use full name if not found
            row.extend([
                item_type_data[item_type]["item_qty"],
                item_type_data[item_type]["rate_per_kg"],
                item_type_data[item_type]["item_qty"] * item_type_data[item_type]["rate_per_kg"],
                item_type_data[item_type]["qty_kg"]  # Adding the qty (Kg) to the row
            ])

        row.append(cyl_qty_total)  # Append total quantity across all item types to the row
        row.append(kg_qty_total)
        row.append(kg_qty_total / 1000)  # Append total quantity across all item types in MT to the row

        data.append(row)

        total_sum_1000 += kg_qty_total / 1000

    heading_row = ["<h5>" + _("Today Sale") + "</h5>"] + [""] * (len(columns) - 2)  # heading row
    heading_row.append(total_sum_1000)
    data.insert(0, heading_row)

    return columns, data

# def get_sales_data(filters):
#     # Mapping of full item type names to abbreviated forms
#     item_type_abbreviations = {
#         "Domestic": "DM",
#         "Fiber Domestic": "FD",
#         "Commercial": "CM",
#         "Regular": "RG"
#     }

#     columns = [
#         _("Company") + ":Link/Company:170",
#         _("Customer") + ":Link/Customer:120",
#         # _("Customer Name") + ":Data:120",
#         _("Sale Amount (Rs.)") + ":Currency:120",
#     ]

#     item_types = ["Domestic", "Fiber Domestic", "Commercial", "Regular"]

#     for item_type in item_types:
#         abbreviated_name = item_type_abbreviations.get(item_type, item_type)  # Get abbreviation or use full name if not found
#         columns.extend([
#             _(abbreviated_name + " Qty (Cyl)") + ":Float:50",
#             _(abbreviated_name + " Rate (Cyl)") + ":Currency:120",
#             # _(item_type + " Total") + ":Currency:120"
#         ])

#     columns.extend([
#         _("Sale Qty (Cyl)") + ":Float:60",  # New column for total quantity across all item types
#         _("Sale Qty (MT)") + ":Float:60"
#     ])

#     data = []

#     sales_invoices = get_sales_invoices(filters)

#     total_sum_1000 = 0

#     for invoice in sales_invoices:
#         row = [
#             invoice.get("company"),
#             invoice.get("customer"),
#             # invoice.get("customer_name"),
#             invoice.get("grand_total")
#         ]

#         item_type_data = {item_type: {"item_qty": 0, "rate_per_kg": 0} for item_type in item_types}

#         cyl_qty_total = 0  # Total quantity across all item types

#         for item in invoice["items"]:
#             item_type = item.get("item_type")
#             if item_type in item_types:
#                 item_qty = item.get("item_qty")
#                 item_type_data[item_type]["item_qty"] += item_qty
#                 item_type_data[item_type]["rate_per_kg"] = item.get("rate_per_kg")
#                 cyl_qty_total += item_qty  # Add item quantity to the total

#         for item_type in item_types:
#             abbreviated_name = item_type_abbreviations.get(item_type, item_type)  # Get abbreviation or use full name if not found
#             row.extend([
#                 item_type_data[item_type]["item_qty"],
#                 # item_type_data[item_type]["rate_per_kg"],
#                 item_type_data[item_type]["item_qty"] * item_type_data[item_type]["rate_per_kg"]
#             ])

#         row.append(cyl_qty_total)  # Append total quantity across all item types to the row
#         row.append(cyl_qty_total / 1000)  # Append total quantity across all item types in MT to the row

#         data.append(row)

#         total_sum_1000 += cyl_qty_total / 1000

#     heading_row = ["<h5>" + _("Today Sale") + "</h5>"] + [""] * (len(columns) - 2)  # heading row
#     heading_row.append(total_sum_1000)
#     data.insert(0, heading_row)

#     return columns, data

# def get_sales_data(filters):
#     columns = [
#         _("Company") + ":Link/Company:240",
#         _("Customer") + ":Link/Customer:120",
#         # _("Customer Name") + ":Data:120",
#         _("Sale Amount (Rs.)") + ":Currency:120",
#     ]

#     item_types = ["Domestic", "Fiber Domestic", "Commercial", "Regular"]

#     for item_type in item_types:
#         columns.extend([
#             _(item_type + " Qty (Cyl)") + ":Float:120",
#             _(item_type + " Rate (Cyl)") + ":Currency:120",
#             # _(item_type + " Total") + ":Currency:120"
#         ])

#     columns.extend([
#         _("Sale Qty (Cyl)") + ":Float:120",  # New column for total quantity across all item types
#         _("Sale Qty (MT)") + ":Float:120"
#     ])

#     data = []

#     sales_invoices = get_sales_invoices(filters)

#     total_sum_1000 = 0

#     for invoice in sales_invoices:
#         row = [
#             invoice.get("company"),
#             invoice.get("customer"),
#             # invoice.get("customer_name"),
#             invoice.get("grand_total")
#         ]

#         item_type_data = {item_type: {"item_qty": 0, "rate_per_kg": 0} for item_type in item_types}

#         cyl_qty_total = 0  # Total quantity across all item types

#         for item in invoice["items"]:
#             item_type = item.get("item_type")
#             if item_type in item_types:
#                 item_qty = item.get("item_qty")
#                 item_type_data[item_type]["item_qty"] += item_qty
#                 item_type_data[item_type]["rate_per_kg"] = item.get("rate_per_kg")
#                 cyl_qty_total += item_qty  # Add item quantity to the total

#         for item_type in item_types:
#             row.extend([
#                 item_type_data[item_type]["item_qty"],
#                 # item_type_data[item_type]["rate_per_kg"],
#                 item_type_data[item_type]["item_qty"] * item_type_data[item_type]["rate_per_kg"]
#             ])

#         row.append(cyl_qty_total)  # Append total quantity across all item types to the row
#         row.append(cyl_qty_total / 1000)  # Append total quantity across all item types in MT to the row

#         data.append(row)

#         total_sum_1000 += cyl_qty_total / 1000

#     heading_row = ["<h5>" + _("Today Sale") + "</h5>"] + [""] * (len(columns) - 2)  # heading row
#     heading_row.append(total_sum_1000)
#     data.insert(0, heading_row)

#     return columns, data



def get_purchase_data(filters):
    conditions = ""

    if filters.get("from_date"):
        conditions += f" AND pi.posting_date >= '{filters.get('from_date')}'"

    if filters.get("to_date"):
        conditions += f" AND pi.posting_date <= '{filters.get('to_date')}'"

    if filters.get("company"):
        conditions += f" AND pi.company = '{filters.get('company')}'"
    
    if filters.get("supplier"):
        conditions += f" AND pi.supplier = '{filters.get('supplier')}'"
    
    if filters.get("cost_center"):
        conditions += f" AND pi.cost_center = '{filters.get('cost_center')}'"
    
    purchase_invoices = frappe.db.sql(
        f"""
        SELECT
            pi.supplier, pi.supplier_name, pi.supplier_balance, 
            pi.grand_total as invoice_amount,
            (pi.grand_total - pi.outstanding_amount) as payment_amount, 
            (pi.supplier_balance + pi.grand_total) - (pi.grand_total - pi.outstanding_amount) as party_outstanding, pi.cost_center
        FROM
            `tabPurchase Invoice` pi
        LEFT JOIN
            `tabPurchase Invoice Item` pii ON pi.name = pii.parent
        WHERE
            pi.docstatus = 1 {conditions}
        ORDER BY
            pi.creation DESC
        """,
        as_dict=True,
    )

    data = []
    for invoice in purchase_invoices:
        data.append([invoice.get("supplier"), invoice.get("supplier_balance"), invoice.get("invoice_amount"), invoice.get("payment_amount"), invoice.get("party_outstanding")])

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

    
    if filters.get("cost_center"):
        conditions += f" AND si.cost_center = '{filters.get('cost_center')}'"

    sales_invoices = frappe.db.sql(
        f"""
        SELECT
            si.name as invoice_id, si.company, si.customer, si.customer_name, si.grand_total, si.cost_center,
            sii.item_type, sii.item_qty, sii.rate_per_kg, sii.qty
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


def get_calculation_data(filters):
    conditions = ""

    if filters.get("from_date"):
        conditions += f" AND pi.posting_date >= '{filters.get('from_date')}'"

    if filters.get("to_date"):
        conditions += f" AND pi.posting_date <= '{filters.get('to_date')}'"

    if filters.get("company"):
        conditions += f" AND pi.company = '{filters.get('company')}'"

    if filters.get("warehouse"):
        conditions += f" AND pi.set_warehouse = '{filters.get('warehouse')}'"

    purchase_invoices = frappe.db.sql(
        f"""
        SELECT
            SUM(pi.total_quantity_gross_gas) as kanta_weight, pi.set_warehouse as warehouse
        FROM
            `tabPurchase Invoice` pi
        WHERE
            pi.docstatus = 1 {conditions}
        """,
        as_dict=True,
    )

    return [(invoice.get("kanta_weight") or 0) for invoice in purchase_invoices]

def get_filters():
    return [
        _("Report Type") + ":Select:Sales\nPurchase\nStock\nBalances",
        _("Posting Date") + ":Date",
        _("Company") + ":Link/Company",
        _("Customer") + ":Link/Customer"
    ]


# So, in this below method I want to show this column _("Sale Qty (MT)") + ":Float:120" after this  _("Customer Name") + ":Data:120" Column how can I please help me
# def get_sales_data(filters):
#     columns = [
#         _("Company") + ":Link/Company:240",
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

#     columns.extend([
#         _("Sale Qty (Cyl)") + ":Float:120",  # New column for total quantity across all item types
#         _("Sale Qty (MT)") + ":Float:120"
#     ])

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

#         cyl_qty_total = 0  # Total quantity across all item types

#         for item in invoice["items"]:
#             item_type = item.get("item_type")
#             if item_type in item_types:
#                 item_qty = item.get("item_qty")
#                 item_type_data[item_type]["item_qty"] += item_qty
#                 item_type_data[item_type]["rate_per_kg"] = item.get("rate_per_kg")
#                 cyl_qty_total += item_qty  # Add item quantity to the total

#         for item_type in item_types:
#             row.extend([
#                 item_type_data[item_type]["item_qty"],
#                 item_type_data[item_type]["rate_per_kg"],
#                 item_type_data[item_type]["item_qty"] * item_type_data[item_type]["rate_per_kg"]
#             ])

#         row.append(cyl_qty_total)  # Append total quantity across all item types to the row
#         row.append(cyl_qty_total / 1000)  # Append total quantity across all item types in MT to the row

#         data.append(row)

#         total_sum_1000 += cyl_qty_total / 1000

#     heading_row = ["<h5>" + _("Today Sale") + "</h5>"] + [""] * (len(columns) - 2)  # heading row
#     heading_row.append(total_sum_1000)
#     data.insert(0, heading_row)

#     return columns, data




# import frappe
# from frappe import _
# from console import console


# def execute(filters=None):
#     report_type = filters.get("report_type")

#     if report_type == "Sales":
#         # Execute sales report logic
#         columns, data, report_summary = execute_sales_report(filters)
#     elif report_type == "Purchase":
#         # Execute purchase report logic
#         columns, data, report_summary = execute_purchase_report(filters)
#     elif report_type == "Stock":
#         # Execute calculation report logic
#         columns, data, report_summary = execute_calculation_report(filters)
#     elif report_type == "Balances":
#         # Execute balances report logic
#         columns, data, report_summary = execute_balances_report(filters)
#     else:
#         return [], [], []

#     return columns, data, report_summary



# def execute_sales_report(filters):
#     columns = [
#         _("Company") + ":Link/Company:120",
#         _("Customer") + ":Link/Customer:120",
#         _("Customer Name") + ":Data:120",
#         _("Total / 1000") + ":Currency:120",
#         _("Grand Total") + ":Currency:120",
#     ]

#     item_types = ["Domestic", "Fiber Domestic", "Commercial", "Regular"]

#     for item_type in item_types:
#         columns.extend([
#             _(item_type + " Qty (Cyl)") + ":Float:120",
#             _(item_type + " Rate (Cyl)") + ":Currency:120",
#             # _(item_type + " Total") + ":Currency:120"
#         ])

#     # columns.append(_("Total / 1000") + ":Currency:120")

#     # Current day Working
#     current_day_columns, current_day_data = get_sales_data(filters)

#     # Previous day Working
#     previous_day_filters = filters.copy()
#     previous_day_filters["to_date"] = frappe.utils.add_days(filters.get("from_date"), -1)
#     previous_day_filters["from_date"] = previous_day_filters["to_date"]
#     previous_day_columns, previous_day_data = get_sales_data(previous_day_filters)

#     previous_day_total_index = len(previous_day_columns) - 2  # Index of the "Total / 1000" column
#     previous_day_total = sum(row[previous_day_total_index] for row in previous_day_data[1:]) if previous_day_data else 0

#     heading_row_prev = ["<h5>" + _("Previous Day Sale") + "</h5>"] + [""] * (len(current_day_columns) - 2)
#     heading_row_prev.append(previous_day_total)
#     current_day_data.insert(0, heading_row_prev)

#     # Total sale for today
#     total_sale_today = sum(row[-1] for row in current_day_data[1:])

#     # Today sales (Total Sale + Prev Total Sale)
#     today_sales = (total_sale_today / 2) + previous_day_total

#     # Today sales heading
#     heading_row_today = ["<h5 style='color: red;'>" + _("Total Sales") + "</h5>"] + [""] * (len(current_day_columns) - 2)
#     heading_row_today.append(today_sales)
#     current_day_data.insert(2, heading_row_today)


#     today_sales_amount = sum(float(row[3]) if row[3] != '' else 0 for row in current_day_data[1:])  # Check for empty string

#     # Today sales amount heading
#     heading_row_sales_amount = ["<h5 style='color: blue;'>" + _("Today Sales Amount") + "</h5>"] + [""] * (len(current_day_columns) - 2)
#     heading_row_sales_amount.append(today_sales_amount)
#     current_day_data.insert(3, heading_row_sales_amount)
#     average_sales = (today_sales_amount / (total_sale_today / 2)) / 84.745

#     # Average sales heading
#     heading_row_average = ["<h5 style='color: green'>" + _("Average") + "</h5>"] + [""] * (len(current_day_columns) - 2)
#     heading_row_average.append(average_sales)
#     current_day_data.insert(4, heading_row_average)

#     report_summary = [
#         {"label": _("Today Sale"), "value": total_sale_today},
#         {"label": _("Previous Sale"), "value": previous_day_total},
#         {"label": _("Total Sales"), "value": today_sales}
#     ]

#     return current_day_columns, current_day_data, report_summary


# def execute_purchase_report(filters):
#     columns = [
#         _("Supplier") + ":Link/Supplier:240",
#         _("Supplier Name") + ":Data:240",
#         _("Outstanding Amount") + ":Currency:240",
#         _("Invoice Amount") + ":Currency:240",
#         _("Supplier Balance") + ":Currency:240",
        
#     ]

#     data = get_purchase_data(filters)

#     report_summary = [
#         {"label": _("Total Suppliers"), "value": len(data)},
#         {"label": _("Total Outstanding Amount"), "value": sum(row[2] for row in data)},
#     ]

#      # Fetch total outstanding amount from Purchase Invoice
#     # total_supplier_purchases = get_total_supplier_purchases(filters)

#     # # Add additional row for Total Supplier Purchases with font size
#     # supplier_purchases_row = ["<span style='font-size: 16px;'>Total Supplier Purchases</span>", None, total_supplier_purchases]
#     # data.append(supplier_purchases_row)
#     # # Fetch debit amount from GL Entry for Creditors - SL
#     # debit_amount = get_creditors_debit_amount(filters)

#     # # Add additional row for Payment with font size
#     # payment_row = ["<span style='font-size: 16px;'>Total Payments Supplier</span>", None, debit_amount]
#     # data.append(payment_row)

#     # # Fetch total sales amount from Sales Invoice
#     # sales_amount_total = get_sales_amount_total(filters)

#     # # Add additional row for Sales Amount Total with font size
#     # sales_amount_row = ["<span style='font-size: 16px;'>Total Customer Sales</span>", None, sales_amount_total]
#     # data.append(sales_amount_row)

#     # credit_amount = get_debtors_credit_amount(filters)

#     # # Add additional row for Customer Payment Receive with font size
#     # customer_payment_row = ["<span style='font-size: 16px;'>Total Receipts Customer</span>", None, credit_amount]
#     # data.append(customer_payment_row)

#     return columns, data, report_summary

# def execute_balances_report(filters):
#     columns = [
#         _("Summarize Total") + ":Data:240",
#         _("Amount") + ":Currency:240",
#     ]
#     data = []
#     total_supplier_purchases = get_total_supplier_purchases(filters)

#     # Add additional row for Total Supplier Purchases with font size
#     supplier_purchases_row = ["<span style='font-size: 16px;'>Total Supplier Purchases</span>", total_supplier_purchases]
#     data.append(supplier_purchases_row)
#     # Fetch debit amount from GL Entry for Creditors - SL
#     debit_amount = get_creditors_debit_amount(filters)

#     # Add additional row for Payment with font size
#     payment_row = ["<span style='font-size: 16px;'>Total Payments Supplier</span>", debit_amount]
#     data.append(payment_row)


#     # Calculate Total Supplier Balance
#     if total_supplier_purchases is not None and debit_amount is not None:
#         # Calculate Total Supplier Balance
#         total_supplier_balance = total_supplier_purchases - debit_amount
        
#         # Add additional row for Total Supplier Balance with font size
#         supplier_balance_row = ["<span style='font-size: 16px; color: red;'>Total Supplier Balance</span>", total_supplier_balance]
#         data.append(supplier_balance_row)

#     # Fetch total sales amount from Sales Invoice
#     sales_amount_total = get_sales_amount_total(filters)

#     # Add additional row for Sales Amount Total with font size
#     sales_amount_row = ["<span style='font-size: 16px;'>Total Customer Sales</span>", sales_amount_total]
#     data.append(sales_amount_row)

#     credit_amount = get_debtors_credit_amount(filters)

#     # Add additional row for Customer Payment Receive with font size
#     customer_payment_row = ["<span style='font-size: 16px;'>Total Receipts Customer</span>", credit_amount]
#     data.append(customer_payment_row)



#     if sales_amount_total is not None and credit_amount is not None:
#         # Calculate Total Supplier Balance
#         total_customer_balance = sales_amount_total - credit_amount
        
#         # Add additional row for Total Supplier Balance with font size
#         supplier_balance_row = ["<span style='font-size: 16px; color: green;'>Total Customer Balance</span>", total_customer_balance]
#         data.append(supplier_balance_row)
#     # Fetch total supplier purchases
#     # total_supplier_purchases = get_total_supplier_purchases(filters)
#     # # Fetch total payments to suppliers
#     # debit_amount = get_creditors_debit_amount(filters)
#     # # Fetch total customer sales
#     # sales_amount_total = get_sales_amount_total
#     # # Fetch total receipts from customers
#     # credit_amount = get_debtors_credit_amount(filters)

#     # data = [
#     #     [_("Total Supplier Purchases"), total_supplier_purchases],
#     #     [_("Total Payments Supplier"), debit_amount],
#     #     [_("Total Customer Sales"), sales_amount_total],
#     #     [_("Total Receipts Customer"), credit_amount]
#     # ]

#     report_summary = [
#         {"label": _("Total Supplier Purchases"), "value": total_supplier_purchases},
#         {"label": _("Total Payments Supplier"), "value": debit_amount},
#         {"label": _("Total Customer Sales"), "value": sales_amount_total},
#         {"label": _("Total Receipts Customer"), "value": credit_amount}
#     ]

#     return columns, data, report_summary



# def get_total_supplier_purchases(filters):
#     conditions = ""

#     if filters.get("from_date"):
#         conditions += f" AND pi.posting_date >= '{filters.get('from_date')}'"

#     if filters.get("to_date"):
#         conditions += f" AND pi.posting_date <= '{filters.get('to_date')}'"

#     if filters.get("cost_center"):
#         conditions += f" AND cost_center = '{filters.get('cost_center')}'"

#     company = filters.get("company")

#     # Query to fetch total outstanding amount from Purchase Invoice
#     total_purchases_query = f"""
#         SELECT SUM(pi.outstanding_amount) as total_outstanding_amount, pi.cost_center
#         FROM `tabPurchase Invoice` pi
#         WHERE pi.docstatus = 1 {conditions}
#         {'AND pi.company = %s' if company else ''}
#     """

#     if company:
#         total_supplier_purchases = frappe.db.sql(total_purchases_query, company, as_dict=True)[0].get('total_outstanding_amount', 0)
#     else:
#         total_supplier_purchases = frappe.db.sql(total_purchases_query, as_dict=True)[0].get('total_outstanding_amount', 0)

#     return total_supplier_purchases


# def get_sales_amount_total(filters):
#     conditions = ""

#     if filters.get("from_date"):
#         conditions += f" AND posting_date >= '{filters.get('from_date')}'"

#     if filters.get("to_date"):
#         conditions += f" AND posting_date <= '{filters.get('to_date')}'"

#     if filters.get("cost_center"):
#         conditions += f" AND cost_center = '{filters.get('cost_center')}'"
    
#     company = filters.get("company")

#     # Query to fetch grand_total from Sales Invoice
#     sales_amount_query = f"""
#         SELECT SUM(grand_total) as sales_amount_total, cost_center
#         FROM `tabSales Invoice`
#         WHERE docstatus = 1 {conditions}
#         {'AND company = %s' if company else ''}
#     """

#     if company:
#         sales_amount_total = frappe.db.sql(sales_amount_query, company, as_dict=True)[0].get('sales_amount_total', 0)
#     else:
#         sales_amount_total = frappe.db.sql(sales_amount_query, as_dict=True)[0].get('sales_amount_total', 0)

#     return sales_amount_total

# def get_debtors_credit_amount(filters):
#     conditions = ""

#     if filters.get("from_date"):
#         conditions += f" AND posting_date >= '{filters.get('from_date')}'"

#     if filters.get("to_date"):
#         conditions += f" AND posting_date <= '{filters.get('to_date')}'"

#     if filters.get("cost_center"):
#         conditions += f" AND cost_center = '{filters.get('cost_center')}'"

#     company = filters.get("company")

#     # Query to fetch debit_amount from GL Entry where account == 'Creditors - SL'
#     gl_entry_query = f"""
#         SELECT SUM(credit) as credit_amount, cost_center
#         FROM `tabGL Entry`
#         WHERE account = 'Debtors - SL' {conditions}
#         {'AND company = %s' if company else ''}
#     """

#     if company:
#         credit_amount = frappe.db.sql(gl_entry_query, company, as_dict=True)[0].get('credit_amount', 0)
#     else:
#         credit_amount = frappe.db.sql(gl_entry_query, as_dict=True)[0].get('credit_amount', 0)

#     return credit_amount



# def get_creditors_debit_amount(filters):
#     conditions = ""

#     if filters.get("from_date"):
#         conditions += f" AND posting_date >= '{filters.get('from_date')}'"

#     if filters.get("to_date"):
#         conditions += f" AND posting_date <= '{filters.get('to_date')}'"
    
#     if filters.get("cost_center"):
#         conditions += f" AND cost_center = '{filters.get('cost_center')}'"

#     company = filters.get("company")

#     # Query to fetch debit_amount from GL Entry where account == 'Creditors - SL'
#     gl_entry_query = f"""
#         SELECT SUM(debit) as debit_amount, cost_center
#         FROM `tabGL Entry`
#         WHERE account = 'Creditors - SL' {conditions}
#         {'AND company = %s' if company else ''}
#     """

#     if company:
#         debit_amount = frappe.db.sql(gl_entry_query, company, as_dict=True)[0].get('debit_amount', 0)
#     else:
#         debit_amount = frappe.db.sql(gl_entry_query, as_dict=True)[0].get('debit_amount', 0)

#     return debit_amount

# def get_calculation_opening(filters):
#     conditions = ""

#     if filters.get("from_date"):
#         conditions += f" AND sle.posting_date <= '{filters.get('from_date')}'"

#     warehouses = frappe.db.get_list("Warehouse", filters={"company": filters.get("company")}, pluck="name")
#     opening_stock = 0
#     warehouses_cond = " and warehouse in ({})".format(", ".join([f"'{wh}'" for wh in warehouses]))
#     sql_query = f"""
#             SELECT
#                 item_code,
#                 qty_after_transaction,
#                 posting_date
#             FROM
#                 `tabStock Ledger Entry`
#             WHERE
#                 posting_date <= '{filters.get('from_date')}'  
#                 AND is_cancelled = 0
#                 {warehouses_cond}
#     """

#     sles_query = frappe.db.sql(sql_query, as_dict=True, debug=True)
#     for sle in sles_query:
#         opening_stock += sle.get("qty_after_transaction")
    
#     return round(opening_stock, 2)


# def execute_calculation_report(filters):
#     columns = [
#         _("Opening") + ":Data:120",
#         _("Kanta Weight") + ":Data:120",
#         _("Total") + ":Currency:120",
#     ]

#     opening_stock = get_calculation_opening(filters)
#     data = get_calculation_data(filters)

#     kanta_weight = sum(data)  # Summing up the Kanta Weight values
#     line_loss_value = (kanta_weight * 0.25) / 100  # Calculating Line Loss value
#     received_weight = kanta_weight - line_loss_value  # Calculating Received Weight

#     # Calculate Total
#     total = received_weight + opening_stock

#     report_summary = [
#         {"label": _("Opening"), "value": opening_stock},
#         {"label": _("Total Kanta Weight"), "value": kanta_weight},
#         {"label": _("Line Loss"), "value": line_loss_value},
#         {"label": _("Received Weight"), "value": received_weight},
#         {"label": _("TOTAL"), "value": total},  # Add TOTAL row to the report summary
#     ]

#     return columns, [
#         ["Opening", opening_stock, None],
#         ["Kanta Weight", kanta_weight, None],
#         ["Line Loss", line_loss_value, None],
#         ["Received Weight", received_weight, None],
#         ["TOTAL", total, None],  # Add TOTAL row to the data
#     ], report_summary

#     # return columns, [
#     #     ["<span style='font-size: 16px;'>" + _("Kanta Weight") + "</span>", kanta_weight, None],
#     #     ["<span style='font-size: 16px;'>" + _("Line Loss") + "</span>", line_loss_value, None]
#     #     ["<span style='font-size: 16px;'>" + _("Received Weight") + "</span>", received_weight, None]
#     # ], report_summary
# def get_sales_data(filters):
#     columns = [
#         _("Company") + ":Link/Company:240",
#         _("Customer") + ":Link/Customer:120",
#         # _("Customer Name") + ":Data:120",
#         _("Sale Amount (Rs.)") + ":Currency:120",
#     ]

#     item_types = ["Domestic", "Fiber Domestic", "Commercial", "Regular"]

#     for item_type in item_types:
#         columns.extend([
#             _(item_type + " Qty (Cyl)") + ":Float:120",
#             _(item_type + " Rate (Cyl)") + ":Currency:120",
#             # _(item_type + " Total") + ":Currency:120"
#         ])

#     columns.extend([
#         _("Sale Qty (Cyl)") + ":Float:120",  # New column for total quantity across all item types
#         _("Sale Qty (MT)") + ":Float:120"
#     ])

#     data = []

#     sales_invoices = get_sales_invoices(filters)

#     total_sum_1000 = 0

#     for invoice in sales_invoices:
#         row = [
#             invoice.get("company"),
#             invoice.get("customer"),
#             # invoice.get("customer_name"),
#             invoice.get("grand_total")
#         ]

#         item_type_data = {item_type: {"item_qty": 0, "rate_per_kg": 0} for item_type in item_types}

#         cyl_qty_total = 0  # Total quantity across all item types

#         for item in invoice["items"]:
#             item_type = item.get("item_type")
#             if item_type in item_types:
#                 item_qty = item.get("item_qty")
#                 item_type_data[item_type]["item_qty"] += item_qty
#                 item_type_data[item_type]["rate_per_kg"] = item.get("rate_per_kg")
#                 cyl_qty_total += item_qty  # Add item quantity to the total

#         for item_type in item_types:
#             row.extend([
#                 item_type_data[item_type]["item_qty"],
#                 # item_type_data[item_type]["rate_per_kg"],
#                 item_type_data[item_type]["item_qty"] * item_type_data[item_type]["rate_per_kg"]
#             ])

#         row.append(cyl_qty_total)  # Append total quantity across all item types to the row
#         row.append(cyl_qty_total / 1000)  # Append total quantity across all item types in MT to the row

#         data.append(row)

#         total_sum_1000 += cyl_qty_total / 1000

#     heading_row = ["<h5>" + _("Today Sale") + "</h5>"] + [""] * (len(columns) - 2)  # heading row
#     heading_row.append(total_sum_1000)
#     data.insert(0, heading_row)

#     return columns, data



# # def get_sales_data(filters):
# #     columns = [
# #         _("Company") + ":Link/Company:120",
# #         _("Customer") + ":Link/Customer:120",
# #         _("Customer Name") + ":Data:120",
# #         _("Sale Amount (Rs.)") + ":Currency:120",
# #     ]

# #     item_types = ["Commercial", "Fiber Domestic", "Domestic", "Regular"]

# #     for item_type in item_types:
# #         columns.extend([
# #             _(item_type + " Qty (Cyl)") + ":Float:120",
# #             _(item_type + " Rate (Cyl)") + ":Currency:120",
# #             _(item_type + " Total") + ":Currency:120"
# #         ])

# #     columns.append(_("Sale (MT)") + ":Currency:120")

# #     data = []

# #     sales_invoices = get_sales_invoices(filters)

# #     total_sum_1000 = 0

# #     for invoice in sales_invoices:
# #         row = [
# #             invoice.get("company"),
# #             invoice.get("customer"),
# #             invoice.get("customer_name"),
# #             invoice.get("grand_total")
# #         ]

# #         item_type_data = {item_type: {"item_qty": 0, "rate_per_kg": 0} for item_type in item_types}

# #         for item in invoice["items"]:
# #             item_type = item.get("item_type")
# #             if item_type in item_types:
# #                 item_type_data[item_type]["item_qty"] += item.get("item_qty")
# #                 item_type_data[item_type]["rate_per_kg"] = item.get("rate_per_kg")

# #         total_sum = 0
# #         for item_type in item_types:
# #             total = item_type_data[item_type]["item_qty"] * item_type_data[item_type]["rate_per_kg"]
# #             row.extend([item_type_data[item_type]["item_qty"], item_type_data[item_type]["rate_per_kg"], total])
# #             total_sum += total

# #         row.append(total_sum / 1000)
# #         data.append(row)

# #         total_sum_1000 += total_sum / 1000

# #     heading_row = ["<h5>" + _("Today Sale") + "</h5>"] + [""] * (len(columns) - 2)  # heading row
# #     heading_row.append(total_sum_1000)
# #     data.insert(0, heading_row)

# #     return columns, data
# def get_purchase_data(filters):
#     conditions = ""

#     if filters.get("from_date"):
#         conditions += f" AND pi.posting_date >= '{filters.get('from_date')}'"

#     if filters.get("to_date"):
#         conditions += f" AND pi.posting_date <= '{filters.get('to_date')}'"

#     if filters.get("company"):
#         conditions += f" AND pi.company = '{filters.get('company')}'"
    
#     if filters.get("supplier"):
#         conditions += f" AND pi.supplier = '{filters.get('supplier')}'"
    
#     if filters.get("cost_center"):
#         conditions += f" AND pi.cost_center = '{filters.get('cost_center')}'"
    
#     purchase_invoices = frappe.db.sql(
#         f"""
#         SELECT
#             pi.supplier, pi.supplier_name, pi.supplier_balance, 
#             (pi.total_amount - pi.supplier_balance) as invoice_amount, 
#             pi.total_amount as outstanding_amount, pi.cost_center
#         FROM
#             `tabPurchase Invoice` pi
#         LEFT JOIN
#             `tabPurchase Invoice Item` pii ON pi.name = pii.parent
#         WHERE
#             pi.docstatus = 1 {conditions}
#         ORDER BY
#             pi.creation DESC
#         """,
#         as_dict=True,
#     )

#     data = []
#     for invoice in purchase_invoices:
#         data.append([invoice.get("supplier"), invoice.get("supplier_name"), invoice.get("outstanding_amount"), invoice.get("invoice_amount"), invoice.get("supplier_balance")])

#     return data


# # def get_purchase_data(filters):
# #     conditions = ""

# #     if filters.get("from_date"):
# #         conditions += f" AND pi.posting_date >= '{filters.get('from_date')}'"

# #     if filters.get("to_date"):
# #         conditions += f" AND pi.posting_date <= '{filters.get('to_date')}'"

# #     if filters.get("company"):
# #         conditions += f" AND pi.company = '{filters.get('company')}'"
    
# #     if filters.get("supplier"):
# #         conditions += f" AND pi.supplier = '{filters.get('supplier')}'"
    
# #     if filters.get("cost_center"):
# #         conditions += f" AND pi.cost_center = '{filters.get('cost_center')}'"
    
# #     purchase_invoices = frappe.db.sql(
# #         f"""
# #         SELECT
# #             pi.supplier, pi.supplier_name, pi.supplier_balance, (pi.total_amount - pi.supplier_balance) as invoice_amount, pi.total_amount as outstanding_amount, pi.cost_center
# #         FROM
# #             `tabPurchase Invoice` pi
# #         LEFT JOIN
# #             `tabPurchase Invoice Item` pii ON pi.name = pii.parent
# #         WHERE
# #             pi.docstatus = 1 {conditions}
# #             pi.creation DESC
# #         ORDER BY
# #         """,
# #         as_dict=True,
# #     )

# #     data = []
# #     for invoice in purchase_invoices:
# #         data.append([invoice.get("supplier"), invoice.get("supplier_name"), invoice.get("outstanding_amount"), invoice.get("invoice_amount"), invoice.get("supplier_balance")])

# #     return data

# # def get_purchase_data(filters):
# #     conditions = ""

# #     if filters.get("from_date"):
# #         conditions += f" AND pi.posting_date >= '{filters.get('from_date')}'"

# #     if filters.get("to_date"):
# #         conditions += f" AND pi.posting_date <= '{filters.get('to_date')}'"

# #     if filters.get("company"):
# #         conditions += f" AND pi.company = '{filters.get('company')}'"
    
# #     if filters.get("supplier"):
# #         conditions += f" AND pi.supplier = '{filters.get('supplier')}'"
    

# #     last_purchase_invoice = frappe.db.sql(
# #         f"""
# #         SELECT
# #             pi.supplier, pi.supplier_name, pi.supplier_balance, pi.total_amount as outstanding_amount
# #         FROM
# #             `tabPurchase Invoice` pi
# #         LEFT JOIN
# #             `tabPurchase Invoice Item` pii ON pi.name = pii.parent
# #         WHERE
# #             pi.docstatus = 1 {conditions}
# #         GROUP BY
# #             pi.supplier
# #         ORDER BY
# #             pi.creation DESC
# #         LIMIT 1
        
# #         """,
# #         as_dict=True,
# #     )

# #     data = []
# #     if last_purchase_invoice:
# #         invoice = last_purchase_invoice[0]
# #         data.append([invoice.get("supplier"), invoice.get("supplier_name"), invoice.get("outstanding_amount"), invoice.get("supplier_balance")])

# #     return data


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

    
#     if filters.get("cost_center"):
#         conditions += f" AND si.cost_center = '{filters.get('cost_center')}'"

#     sales_invoices = frappe.db.sql(
#         f"""
#         SELECT
#             si.name as invoice_id, si.company, si.customer, si.customer_name, si.grand_total, si.cost_center,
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


# def get_calculation_data(filters):
#     conditions = ""

#     if filters.get("from_date"):
#         conditions += f" AND pi.posting_date >= '{filters.get('from_date')}'"

#     if filters.get("to_date"):
#         conditions += f" AND pi.posting_date <= '{filters.get('to_date')}'"

#     if filters.get("company"):
#         conditions += f" AND pi.company = '{filters.get('company')}'"

#     if filters.get("warehouse"):
#         conditions += f" AND pi.set_warehouse = '{filters.get('warehouse')}'"

#     purchase_invoices = frappe.db.sql(
#         f"""
#         SELECT
#             SUM(pi.total_quantity_gross_gas) as kanta_weight, pi.set_warehouse as warehouse
#         FROM
#             `tabPurchase Invoice` pi
#         WHERE
#             pi.docstatus = 1 {conditions}
#         """,
#         as_dict=True,
#     )

#     return [(invoice.get("kanta_weight") or 0) for invoice in purchase_invoices]

# def get_filters():
#     return [
#         _("Report Type") + ":Select:Sales\nPurchase\nStock\nBalances",
#         _("Posting Date") + ":Date",
#         _("Company") + ":Link/Company",
#         _("Customer") + ":Link/Customer"
#     ]


# # import frappe
# # from frappe import _
# # from console import console


# # def execute(filters=None):
# #     report_type = filters.get("report_type")

# #     if report_type == "Sales":
# #         # Execute sales report logic
# #         columns, data, report_summary = execute_sales_report(filters)
# #     elif report_type == "Purchase":
# #         # Execute purchase report logic
# #         columns, data, report_summary = execute_purchase_report(filters)
# #     elif report_type == "Calculation":
# #         # Execute calculation report logic
# #         columns, data, report_summary = execute_calculation_report(filters)
# #     else:
# #         return [], [], []

# #     return columns, data, report_summary


# # def execute_sales_report(filters):
# #     columns = [
# #         _("Company") + ":Link/Company:120",
# #         _("Customer") + ":Link/Customer:120",
# #         _("Customer Name") + ":Data:120",
# #         _("Grand Total") + ":Currency:120",
# #     ]

# #     item_types = ["Commercial", "Fiber Domestic", "Domestic", "Regular"]

# #     for item_type in item_types:
# #         columns.extend([
# #             _(item_type + " Qty (Cyl)") + ":Float:120",
# #             _(item_type + " Rate (Cyl)") + ":Currency:120",
# #             _(item_type + " Total") + ":Currency:120"
# #         ])

# #     columns.append(_("Total / 1000") + ":Currency:120")

# #     # Current day Working
# #     current_day_columns, current_day_data = get_sales_data(filters)

# #     # Previous day Working
# #     previous_day_filters = filters.copy()
# #     previous_day_filters["to_date"] = frappe.utils.add_days(filters.get("from_date"), -1)
# #     previous_day_filters["from_date"] = previous_day_filters["to_date"]
# #     previous_day_columns, previous_day_data = get_sales_data(previous_day_filters)

# #     previous_day_total_index = len(previous_day_columns) - 1  # Index of the "Total / 1000" column
# #     previous_day_total = sum(row[previous_day_total_index] for row in previous_day_data[1:]) if previous_day_data else 0

# #     heading_row_prev = ["<h5>" + _("Prev Total Sale") + "</h5>"] + [""] * (len(current_day_columns) - 2)
# #     heading_row_prev.append(previous_day_total)
# #     current_day_data.insert(0, heading_row_prev)

# #     # Total sale for today
# #     total_sale_today = sum(row[-1] for row in current_day_data[1:])

# #     # Today sales (Total Sale + Prev Total Sale)
# #     today_sales = (total_sale_today / 2) + previous_day_total

# #     # Today sales heading
# #     heading_row_today = ["<h5>" + _("Total Sales") + "</h5>"] + [""] * (len(current_day_columns) - 2)
# #     heading_row_today.append(today_sales)
# #     current_day_data.insert(0, heading_row_today)

# #     report_summary = [
# #         {"label": _("Today Sale"), "value": total_sale_today},
# #         {"label": _("Previous Sale"), "value": previous_day_total},
# #         {"label": _("Total Sales"), "value": today_sales}
# #     ]

# #     return current_day_columns, current_day_data, report_summary

# # def execute_purchase_report(filters):
# #     columns = [
# #         _("Supplier") + ":Link/Supplier:240",
# #         _("Supplier Name") + ":Data:240",
# #         _("Outstanding Amount") + ":Currency:240",
# #     ]

# #     data = get_purchase_data(filters)

# #     report_summary = [
# #         {"label": _("Total Suppliers"), "value": len(data)},
# #         {"label": _("Total Outstanding Amount"), "value": sum(row[2] for row in data)},
# #     ]

# #     return columns, data, report_summary
# # def get_calculation_opening(filters):
# #     conditions = ""

# #     if filters.get("from_date"):
# #         conditions += f" AND sle.posting_date <= '{filters.get('from_date')}'"

# #     warehouses = frappe.db.get_list("Warehouse", filters={"company": filters.get("company")}, pluck="name")
# #     opening_stock = 0
# #     warehouses_cond = " and warehouse in ({})".format(", ".join([f"'{wh}'" for wh in warehouses]))
# #     sql_query = f"""
# #             SELECT
# #                 item_code,
# #                 qty_after_transaction,
# #                 posting_date
# #             FROM
# #                 `tabStock Ledger Entry`
# #             WHERE
# #                 posting_date <= '{filters.get('from_date')}'  
# #                 AND is_cancelled = 0
# #                 {warehouses_cond}
# #     """

# #     sles_query = frappe.db.sql(sql_query, as_dict=True, debug=True)
# #     for sle in sles_query:
# #         opening_stock += sle.get("qty_after_transaction")
    
# #     return round(opening_stock, 2)


# # def execute_calculation_report(filters):
# #     columns = [
# #         _("Opening") + ":Data:120",
# #         _("Kanta Weight") + ":Data:120",
# #         _("Total") + ":Currency:120",
# #     ]

# #     opening_stock = get_calculation_opening(filters)
# #     data = get_calculation_data(filters)
# #     total_sum_1000 = get_sales_data(filters)

# #     kanta_weight = sum(data)  # Summing up the Kanta Weight values
# #     line_loss_value = (kanta_weight * 0.25) / 100  # Calculating Line Loss value
# #     received_weight = kanta_weight - line_loss_value  # Calculating Received Weight

# #     # Calculate Total
# #     total = received_weight + opening_stock

# #     report_summary = [
# #         {"label": _("Opening"), "value": opening_stock},
# #         {"label": _("Total Kanta Weight"), "value": kanta_weight},
# #         {"label": _("Line Loss"), "value": line_loss_value},
# #         {"label": _("Received Weight"), "value": received_weight},
# #         {"label": _("TOTAL"), "value": total},  # Add TOTAL row to the report summary
# #     ]

# #     return columns, [
# #         ["Opening", opening_stock, None],
# #         ["Kanta Weight", kanta_weight, None],
# #         ["Line Loss", line_loss_value, None],
# #         ["Received Weight", received_weight, None],
# #         ["TOTAL", total, None],
# #         ["TOTAL SALE", total_sum_1000, None],  # Add TOTAL row to the data
# #     ], report_summary

# #     # return columns, [
# #     #     ["<span style='font-size: 16px;'>" + _("Kanta Weight") + "</span>", kanta_weight, None],
# #     #     ["<span style='font-size: 16px;'>" + _("Line Loss") + "</span>", line_loss_value, None]
# #     #     ["<span style='font-size: 16px;'>" + _("Received Weight") + "</span>", received_weight, None]
# #     # ], report_summary



# # def get_sales_data(filters):
# #     columns = [
# #         _("Company") + ":Link/Company:120",
# #         _("Customer") + ":Link/Customer:120",
# #         _("Customer Name") + ":Data:120",
# #         _("Sale Amount (Rs.)") + ":Currency:120",
# #     ]

# #     item_types = ["Commercial", "Fiber Domestic", "Domestic", "Regular"]

# #     for item_type in item_types:
# #         columns.extend([
# #             _(item_type + " Qty (Cyl)") + ":Float:120",
# #             _(item_type + " Rate (Cyl)") + ":Currency:120",
# #             _(item_type + " Total") + ":Currency:120"
# #         ])

# #     columns.append(_("Sale (MT)") + ":Currency:120")

# #     data = []

# #     sales_invoices = get_sales_invoices(filters)

# #     total_sum_1000 = 0

# #     for invoice in sales_invoices:
# #         row = [
# #             invoice.get("company"),
# #             invoice.get("customer"),
# #             invoice.get("customer_name"),
# #             invoice.get("grand_total")
# #         ]

# #         item_type_data = {item_type: {"item_qty": 0, "rate_per_kg": 0} for item_type in item_types}

# #         for item in invoice["items"]:
# #             item_type = item.get("item_type")
# #             if item_type in item_types:
# #                 item_type_data[item_type]["item_qty"] += item.get("item_qty")
# #                 item_type_data[item_type]["rate_per_kg"] = item.get("rate_per_kg")

# #         total_sum = 0
# #         for item_type in item_types:
# #             total = item_type_data[item_type]["item_qty"] * item_type_data[item_type]["rate_per_kg"]
# #             row.extend([item_type_data[item_type]["item_qty"], item_type_data[item_type]["rate_per_kg"], total])
# #             total_sum += total

# #         row.append(total_sum / 1000)
# #         data.append(row)

# #         total_sum_1000 += total_sum / 1000

# #     heading_row = ["<h5>" + _("Today Sale") + "</h5>"] + [""] * (len(columns) - 2)  # heading row
# #     heading_row.append(total_sum_1000)
# #     data.insert(0, heading_row)

# #     return columns, data,total_sum_1000


# # def get_purchase_data(filters):
# #     conditions = ""

# #     if filters.get("from_date"):
# #         conditions += f" AND pi.posting_date >= '{filters.get('from_date')}'"

# #     if filters.get("to_date"):
# #         conditions += f" AND pi.posting_date <= '{filters.get('to_date')}'"

# #     if filters.get("company"):
# #         conditions += f" AND pi.company = '{filters.get('company')}'"

# #     purchase_invoices = frappe.db.sql(
# #         f"""
# #         SELECT
# #             pi.supplier, pi.supplier_name, SUM(pi.outstanding_amount) as outstanding_amount
# #         FROM
# #             `tabPurchase Invoice` pi
# #         LEFT JOIN
# #             `tabPurchase Invoice Item` pii ON pi.name = pii.parent
# #         WHERE
# #             pi.docstatus = 1 {conditions}
# #         GROUP BY
# #             pi.supplier
# #         """,
# #         as_dict=True,
# #     )

# #     data = []
# #     for invoice in purchase_invoices:
# #         data.append([invoice.get("supplier"), invoice.get("supplier_name"), invoice.get("outstanding_amount")])

# #     return data


# # def get_sales_invoices(filters):
# #     conditions = ""

# #     if filters.get("from_date"):
# #         conditions += f" AND si.posting_date >= '{filters.get('from_date')}'"

# #     if filters.get("to_date"):
# #         conditions += f" AND si.posting_date <= '{filters.get('to_date')}'"

# #     if filters.get("company"):
# #         conditions += f" AND si.company = '{filters.get('company')}'"

# #     if filters.get("customer"):
# #         conditions += f" AND si.customer = '{filters.get('customer')}'"

# #     sales_invoices = frappe.db.sql(
# #         f"""
# #         SELECT
# #             si.name as invoice_id, si.company, si.customer, si.customer_name, si.grand_total, 
# #             sii.item_type, sii.item_qty, sii.rate_per_kg
# #         FROM
# #             `tabSales Invoice` si
# #         LEFT JOIN
# #             `tabSales Invoice Item` sii ON si.name = sii.parent
# #         WHERE
# #             si.docstatus = 1 {conditions}
# #         """,
# #         as_dict=True,
# #     )

# #     grouped_invoices = {}
# #     for invoice in sales_invoices:
# #         invoice_id = invoice.pop("invoice_id")
# #         if invoice_id not in grouped_invoices:
# #             grouped_invoices[invoice_id] = {"items": [], **invoice}
# #         grouped_invoices[invoice_id]["items"].append(invoice)

# #     return list(grouped_invoices.values())


# # def get_calculation_data(filters):
# #     conditions = ""

# #     if filters.get("from_date"):
# #         conditions += f" AND pi.posting_date >= '{filters.get('from_date')}'"

# #     if filters.get("to_date"):
# #         conditions += f" AND pi.posting_date <= '{filters.get('to_date')}'"

# #     if filters.get("company"):
# #         conditions += f" AND pi.company = '{filters.get('company')}'"

# #     purchase_invoices = frappe.db.sql(
# #         f"""
# #         SELECT
# #             SUM(pi.total_quantity_gross_gas) as kanta_weight
# #         FROM
# #             `tabPurchase Invoice` pi
# #         WHERE
# #             pi.docstatus = 1 {conditions}
# #         """,
# #         as_dict=True,
# #     )

# #     return [(invoice.get("kanta_weight") or 0) for invoice in purchase_invoices]

# # def get_filters():
# #     return [
# #         _("Report Type") + ":Select:Sales\nPurchase\nCalculation",
# #         _("Posting Date") + ":Date",
# #         _("Company") + ":Link/Company",
# #         _("Customer") + ":Link/Customer"
# #     ]


# # # import frappe
# # # from frappe import _
# # # from console import console


# # # def execute(filters=None):
# # #     report_type = filters.get("report_type")

# # #     if report_type == "Sales":
# # #         # Execute sales report logic
# # #         current_day_columns, current_day_data, report_summary, total_sale_today = execute_sales_report(filters)
# # #     elif report_type == "Purchase":
# # #         # Execute purchase report logic
# # #         columns, data, report_summary = execute_purchase_report(filters)
# # #     elif report_type == "Calculation":
# # #         # Execute calculation report logic
# # #         columns, data, report_summary = execute_calculation_report(filters)
# # #     else:
# # #         return [], [], []

# # #     return current_day_columns, current_day_data, report_summary



# # # def execute_sales_report(filters):
# # #     columns = [
# # #         _("Company") + ":Link/Company:120",
# # #         _("Customer") + ":Link/Customer:120",
# # #         _("Customer Name") + ":Data:120",
# # #         _("Grand Total") + ":Currency:120",
# # #     ]

# # #     item_types = ["Commercial", "Fiber Domestic", "Domestic", "Regular"]

# # #     for item_type in item_types:
# # #         columns.extend([
# # #             _(item_type + " Qty (Cyl)") + ":Float:120",
# # #             _(item_type + " Rate (Cyl)") + ":Currency:120",
# # #             _(item_type + " Total") + ":Currency:120"
# # #         ])

# # #     columns.append(_("Total / 1000") + ":Currency:120")

# # #     # Current day Working
# # #     current_day_columns, current_day_data = get_sales_data(filters)

# # #     # Previous day Working
# # #     previous_day_filters = filters.copy()
# # #     previous_day_filters["to_date"] = frappe.utils.add_days(filters.get("from_date"), -1)
# # #     previous_day_filters["from_date"] = previous_day_filters["to_date"]
# # #     previous_day_columns, previous_day_data = get_sales_data(previous_day_filters)

# # #     previous_day_total_index = len(previous_day_columns) - 1  # Index of the "Total / 1000" column
# # #     previous_day_total = sum(row[previous_day_total_index] for row in previous_day_data[1:]) if previous_day_data else 0

# # #     heading_row_prev = ["<h5>" + _("Prev Total Sale") + "</h5>"] + [""] * (len(current_day_columns) - 2)
# # #     heading_row_prev.append(previous_day_total)
# # #     current_day_data.insert(0, heading_row_prev)

# # #     # Total sale for today
# # #     total_sale_today = sum(row[-1] for row in current_day_data[1:])

# # #     # Today sales (Total Sale + Prev Total Sale)
# # #     today_sales = (total_sale_today / 2) + previous_day_total

# # #     # Today sales heading
# # #     heading_row_today = ["<h5>" + _("Total Sales") + "</h5>"] + [""] * (len(current_day_columns) - 2)
# # #     heading_row_today.append(today_sales)
# # #     current_day_data.insert(0, heading_row_today)

# # #     report_summary = [
# # #         {"label": _("Today Sale"), "value": total_sale_today},
# # #         {"label": _("Previous Sale"), "value": previous_day_total},
# # #         {"label": _("Total Sales"), "value": today_sales}
# # #     ]
# # #     console(total_sale_today).log() 
# # #     return current_day_columns, current_day_data, report_summary, total_sale_today


# # # def execute_purchase_report(filters):
# # #     columns = [
# # #         _("Supplier") + ":Link/Supplier:240",
# # #         _("Supplier Name") + ":Data:240",
# # #         _("Outstanding Amount") + ":Currency:240",
# # #     ]

# # #     data = get_purchase_data(filters)

# # #     report_summary = [
# # #         {"label": _("Total Suppliers"), "value": len(data)},
# # #         {"label": _("Total Outstanding Amount"), "value": sum(row[2] for row in data)},
# # #     ]

# # #     return columns, data, report_summary
# # # def get_calculation_opening(filters):
# # #     conditions = ""

# # #     if filters.get("from_date"):
# # #         conditions += f" AND sle.posting_date <= '{filters.get('from_date')}'"

# # #     warehouses = frappe.db.get_list("Warehouse", filters={"company": filters.get("company")}, pluck="name")
# # #     opening_stock = 0
# # #     warehouses_cond = " and warehouse in ({})".format(", ".join([f"'{wh}'" for wh in warehouses]))
# # #     sql_query = f"""
# # #             SELECT
# # #                 item_code,
# # #                 qty_after_transaction,
# # #                 posting_date
# # #             FROM
# # #                 `tabStock Ledger Entry`
# # #             WHERE
# # #                 posting_date <= '{filters.get('from_date')}'  
# # #                 AND is_cancelled = 0
# # #                 {warehouses_cond}
# # #     """

# # #     sles_query = frappe.db.sql(sql_query, as_dict=True, debug=True)
# # #     for sle in sles_query:
# # #         opening_stock += sle.get("qty_after_transaction")
    
# # #     return round(opening_stock, 2)


# # # def execute_calculation_report(filters):
# # #     columns = [
# # #         _("Opening") + ":Data:120",
# # #         _("Kanta Weight") + ":Data:120",
# # #         _("Total") + ":Currency:120",
# # #     ]

# # #     opening_stock = get_calculation_opening(filters)
# # #     data = get_calculation_data(filters)
# # #     total_sale_today = execute_sales_report(filters)



# # #     kanta_weight = sum(data)  # Summing up the Kanta Weight values
# # #     line_loss_value = (kanta_weight * 0.25) / 100  # Calculating Line Loss value
# # #     received_weight = kanta_weight - line_loss_value  # Calculating Received Weight

# # #     # Calculate Total
# # #     total = received_weight + opening_stock

# # #     report_summary = [
# # #         {"label": _("Opening"), "value": opening_stock},
# # #         {"label": _("Total Kanta Weight"), "value": kanta_weight},
# # #         {"label": _("Line Loss"), "value": line_loss_value},
# # #         {"label": _("Received Weight"), "value": received_weight},
# # #         {"label": _("TOTAL"), "value": total},  # Add TOTAL row to the report summary
# # #     ]

# # #     return columns, [
# # #         ["Opening", opening_stock, None],
# # #         ["Kanta Weight", kanta_weight, None],
# # #         ["Line Loss", line_loss_value, None],
# # #         ["Received Weight", received_weight, None],
# # #         ["TOTAL", total, None],
# # #         ["TOTAL SALE", total_sale_today, None],  # Add TOTAL row to the data
# # #     ], report_summary

# # #     # return columns, [
# # #     #     ["<span style='font-size: 16px;'>" + _("Kanta Weight") + "</span>", kanta_weight, None],
# # #     #     ["<span style='font-size: 16px;'>" + _("Line Loss") + "</span>", line_loss_value, None]
# # #     #     ["<span style='font-size: 16px;'>" + _("Received Weight") + "</span>", received_weight, None]
# # #     # ], report_summary



# # # def get_sales_data(filters):
# # #     columns = [
# # #         _("Company") + ":Link/Company:120",
# # #         _("Customer") + ":Link/Customer:120",
# # #         _("Customer Name") + ":Data:120",
# # #         _("Sale Amount (Rs.)") + ":Currency:120",
# # #     ]

# # #     item_types = ["Commercial", "Fiber Domestic", "Domestic", "Regular"]

# # #     for item_type in item_types:
# # #         columns.extend([
# # #             _(item_type + " Qty (Cyl)") + ":Float:120",
# # #             _(item_type + " Rate (Cyl)") + ":Currency:120",
# # #             _(item_type + " Total") + ":Currency:120"
# # #         ])

# # #     columns.append(_("Sale (MT)") + ":Currency:120")

# # #     data = []

# # #     sales_invoices = get_sales_invoices(filters)

# # #     total_sum_1000 = 0

# # #     for invoice in sales_invoices:
# # #         row = [
# # #             invoice.get("company"),
# # #             invoice.get("customer"),
# # #             invoice.get("customer_name"),
# # #             invoice.get("grand_total")
# # #         ]

# # #         item_type_data = {item_type: {"item_qty": 0, "rate_per_kg": 0} for item_type in item_types}

# # #         for item in invoice["items"]:
# # #             item_type = item.get("item_type")
# # #             if item_type in item_types:
# # #                 item_type_data[item_type]["item_qty"] += item.get("item_qty")
# # #                 item_type_data[item_type]["rate_per_kg"] = item.get("rate_per_kg")

# # #         total_sum = 0
# # #         for item_type in item_types:
# # #             total = item_type_data[item_type]["item_qty"] * item_type_data[item_type]["rate_per_kg"]
# # #             row.extend([item_type_data[item_type]["item_qty"], item_type_data[item_type]["rate_per_kg"], total])
# # #             total_sum += total

# # #         row.append(total_sum / 1000)
# # #         data.append(row)

# # #         total_sum_1000 += total_sum / 1000

# # #     heading_row = ["<h5>" + _("Today Sale") + "</h5>"] + [""] * (len(columns) - 2)  # heading row
# # #     heading_row.append(total_sum_1000)
# # #     data.insert(0, heading_row)

# # #     return columns, data


# # # def get_purchase_data(filters):
# # #     conditions = ""

# # #     if filters.get("from_date"):
# # #         conditions += f" AND pi.posting_date >= '{filters.get('from_date')}'"

# # #     if filters.get("to_date"):
# # #         conditions += f" AND pi.posting_date <= '{filters.get('to_date')}'"

# # #     if filters.get("company"):
# # #         conditions += f" AND pi.company = '{filters.get('company')}'"

# # #     purchase_invoices = frappe.db.sql(
# # #         f"""
# # #         SELECT
# # #             pi.supplier, pi.supplier_name, SUM(pi.outstanding_amount) as outstanding_amount
# # #         FROM
# # #             `tabPurchase Invoice` pi
# # #         LEFT JOIN
# # #             `tabPurchase Invoice Item` pii ON pi.name = pii.parent
# # #         WHERE
# # #             pi.docstatus = 1 {conditions}
# # #         GROUP BY
# # #             pi.supplier
# # #         """,
# # #         as_dict=True,
# # #     )

# # #     data = []
# # #     for invoice in purchase_invoices:
# # #         data.append([invoice.get("supplier"), invoice.get("supplier_name"), invoice.get("outstanding_amount")])

# # #     return data


# # # def get_sales_invoices(filters):
# # #     conditions = ""

# # #     if filters.get("from_date"):
# # #         conditions += f" AND si.posting_date >= '{filters.get('from_date')}'"

# # #     if filters.get("to_date"):
# # #         conditions += f" AND si.posting_date <= '{filters.get('to_date')}'"

# # #     if filters.get("company"):
# # #         conditions += f" AND si.company = '{filters.get('company')}'"

# # #     if filters.get("customer"):
# # #         conditions += f" AND si.customer = '{filters.get('customer')}'"

# # #     sales_invoices = frappe.db.sql(
# # #         f"""
# # #         SELECT
# # #             si.name as invoice_id, si.company, si.customer, si.customer_name, si.grand_total, 
# # #             sii.item_type, sii.item_qty, sii.rate_per_kg
# # #         FROM
# # #             `tabSales Invoice` si
# # #         LEFT JOIN
# # #             `tabSales Invoice Item` sii ON si.name = sii.parent
# # #         WHERE
# # #             si.docstatus = 1 {conditions}
# # #         """,
# # #         as_dict=True,
# # #     )

# # #     grouped_invoices = {}
# # #     for invoice in sales_invoices:
# # #         invoice_id = invoice.pop("invoice_id")
# # #         if invoice_id not in grouped_invoices:
# # #             grouped_invoices[invoice_id] = {"items": [], **invoice}
# # #         grouped_invoices[invoice_id]["items"].append(invoice)

# # #     return list(grouped_invoices.values())


# # # def get_calculation_data(filters):
# # #     conditions = ""

# # #     if filters.get("from_date"):
# # #         conditions += f" AND pi.posting_date >= '{filters.get('from_date')}'"

# # #     if filters.get("to_date"):
# # #         conditions += f" AND pi.posting_date <= '{filters.get('to_date')}'"

# # #     if filters.get("company"):
# # #         conditions += f" AND pi.company = '{filters.get('company')}'"

# # #     purchase_invoices = frappe.db.sql(
# # #         f"""
# # #         SELECT
# # #             SUM(pi.total_quantity_gross_gas) as kanta_weight
# # #         FROM
# # #             `tabPurchase Invoice` pi
# # #         WHERE
# # #             pi.docstatus = 1 {conditions}
# # #         """,
# # #         as_dict=True,
# # #     )

# # #     return [(invoice.get("kanta_weight") or 0) for invoice in purchase_invoices]

# # # def get_filters():
# # #     return [
# # #         _("Report Type") + ":Select:Sales\nPurchase\nCalculation",
# # #         _("Posting Date") + ":Date",
# # #         _("Company") + ":Link/Company",
# # #         _("Customer") + ":Link/Customer"
# # #     ]
