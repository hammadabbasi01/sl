# Copyright (c) 2023, hammad and contributors
# For license information, please see license.txt

# import frappe







# # Import frappe module
# import frappe
# from frappe import _

# # Define the custom report
# def execute(filters=None):
#     # Get the list of warehouses
#     warehouses = get_warehouses()

#     # Specify the columns for the report
#     columns = [
#         {"label": "Item Code", "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 120},
#     ]

#     # Add columns for each warehouse
#     for warehouse in warehouses:
#         columns.append({"label": f"Total Quantity - {warehouse}", "fieldname": f"total_qty_{warehouse.replace(' ', '_')}", "fieldtype": "Float", "width": 120})

#     # Fetch data based on the filters
#     data = get_data(filters, warehouses)

#     return columns, data

# # Define the function to fetch data
# def get_data(filters, warehouses):
#     # Initialize data list
#     data = []

#     # Provide a default value for 'item_code' if not present in filters
#     item_code = filters.get("item_code", None)

#     # Query to fetch data from Stock Ledger Entry
#     sql_query = """
#         SELECT
#             sle.item_code,
#             sle.warehouse,
#             COALESCE(SUM(sle.qty_after_transaction), 0) as total_qty
#         FROM
#             `tabStock Ledger Entry` sle
#         WHERE
#             1=1
#             AND (sle.posting_date, sle.warehouse) IN (
#                 SELECT MAX(posting_date), warehouse
#                 FROM `tabStock Ledger Entry`
#                 WHERE item_code = sle.item_code
#                 AND warehouse IS NOT NULL
#                 GROUP BY item_code, warehouse
#             )
#     """

#     # If 'item_code' is provided, add it to the query
#     if item_code:
#         sql_query += " AND sle.item_code = %(item_code)s"

#     # Group by item_code and warehouse
#     sql_query += " GROUP BY sle.item_code, sle.warehouse"

#     # Fetch data from the database
#     result = frappe.db.sql(sql_query, {"item_code": item_code}, as_dict=True)

#     # Create a dictionary to store total quantity for each warehouse
#     warehouse_totals = {warehouse: 0 for warehouse in warehouses}

#     # Process the result and populate data list
#     for row in result:
#         if row.item_code not in [item["item_code"] for item in data]:
#             # If the item is not yet added to the data list, add a new entry
#             item_data = {"item_code": row.item_code}
#             data.append(item_data)
#         else:
#             # Find the item in the data list
#             item_data = next(item for item in data if item["item_code"] == row.item_code)

#         # Add the total quantity to the respective warehouse column
#         item_data[f"total_qty_{row.warehouse.replace(' ', '_')}"] = row.total_qty

#         # Update the total quantity for the warehouse
#         warehouse_totals[row.warehouse] += row.total_qty

#     # Add the total quantity for each warehouse to the data list
#     for item_data in data:
#         for warehouse in warehouses:
#             item_data[f"total_qty_{warehouse.replace(' ', '_')}"] = warehouse_totals[warehouse]

#     return data

# # Define the function to get the list of warehouses
# def get_warehouses():
#     return frappe.get_all("Warehouse", filters={"is_group": 0}, pluck="warehouse_name")




# Import frappe module
import frappe
from frappe import _

# Define the custom report
def execute(filters=None):
    # Get the list of warehouses
    warehouses = get_warehouses()

    # Specify the columns for the report
    columns = [
        {"label": "Item Code", "fieldname": "item_code", "fieldtype": "Link", "options": "Item", "width": 120},
    ]

    # Add columns for each warehouse
    for warehouse in warehouses:
        columns.append({"label": f"Total Quantity - {warehouse}", "fieldname": f"total_qty_{warehouse}", "fieldtype": "Float", "width": 120})

    # Fetch data based on the filters
    data = get_data(filters, warehouses)

    return columns, data

# Define the function to fetch data
def get_data(filters, warehouses):
    # Initialize data list
    data = []

    # Provide a default value for 'item_code' if not present in filters
    item_code = filters.get("item_code", None)

    # Query to fetch data from Stock Ledger Entry
    sql_query = """
        SELECT
            sle.item_code,
            sle.warehouse,
            COALESCE(SUM(sle.qty_after_transaction), 0) as total_qty
        FROM
            `tabStock Ledger Entry` sle
        WHERE
            1=1
            AND (sle.posting_date, sle.warehouse) IN (
                SELECT MAX(posting_date), warehouse
                FROM `tabStock Ledger Entry`
                WHERE item_code = sle.item_code
                AND warehouse IS NOT NULL
                GROUP BY item_code, warehouse
            )
    """

    # If 'item_code' is provided, add it to the query
    if item_code:
        sql_query += " AND sle.item_code = %(item_code)s"

    # Group by item_code and warehouse
    sql_query += " GROUP BY sle.item_code, sle.warehouse"

    # Fetch data from the database
    result = frappe.db.sql(sql_query, {"item_code": item_code}, as_dict=True)

    # Create a dictionary to store total quantity for each warehouse
    warehouse_totals = {warehouse: 0 for warehouse in warehouses}

    # Process the result and populate data list
    for row in result:
        if row.item_code not in [item["item_code"] for item in data]:
            # If the item is not yet added to the data list, add a new entry
            item_data = {"item_code": row.item_code}
            data.append(item_data)
        else:
            # Find the item in the data list
            item_data = next(item for item in data if item["item_code"] == row.item_code)

        # Add the total quantity to the respective warehouse column
        item_data[f"total_qty_{row.warehouse}"] = row.total_qty

        # Update the total quantity for the warehouse
        warehouse_totals[row.warehouse] += row.total_qty

    # Add the total quantity for each warehouse to the data list
    for item_data in data:
        for warehouse in warehouses:
            item_data[f"total_qty_{warehouse}"] = warehouse_totals[warehouse]

    return data

# Define the function to get the list of warehouses
def get_warehouses():
    return frappe.get_all("Warehouse", filters={"is_group": 0}, pluck="warehouse_name")
