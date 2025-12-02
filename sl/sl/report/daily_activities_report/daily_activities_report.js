// Copyright (c) 2024, hammad and contributors
// For license information, please see license.txt
/* eslint-disable */









frappe.query_reports["Daily Activities Report"] = {
    filters: [
        {
            fieldname: "from_date",
            label: __("From Date"),
            fieldtype: "Date",
            default: frappe.datetime.get_today(),
            reqd: 1,
            // read_only: 1,
            
        },
        {
            fieldname: "to_date",
            label: __("To Date"),
            fieldtype: "Date",
            default: frappe.datetime.get_today(),
            reqd: 1,
            // read_only: 1,
            // hidden: 1,
        },
        {
            fieldname: "company",
            label: __("Company"),
            fieldtype: "Link",
            options: "Company",
            default: frappe.defaults.get_user_default("Company"),
        },
		{
			fieldname: "customer",
			label: __("Customer"),
			fieldtype: "Link",
			options: "Customer",
		},
        {
			fieldname: "supplier",
			label: __("Supplier"),
			fieldtype: "Link",
			options: "Supplier",
		},
        {
			fieldname: "warehouse",
			label: __("Warehouse"),
			fieldtype: "Link",
			options: "Warehouse",
		},
        {
			fieldname: "cost_center",
			label: __("Cost Center"),
			fieldtype: "Link",
			options: "Cost Center",
		},
        {
            fieldname: "report_type",
            label: __("Report Type"),
            fieldtype: "Select",
            options: "\nSales\nPurchase\nStock\nBalances",
            // default: "Sales",
            reqd: 1,
            "on_change": function() {
                var reportType = frappe.query_report.get_filter_value("report_type");

        // Hide all filters by default
                frappe.query_report.get_filter("supplier").$wrapper.hide();
                frappe.query_report.get_filter("customer").$wrapper.hide();
                frappe.query_report.get_filter("warehouse").$wrapper.hide();
                frappe.query_report.get_filter("cost_center").$wrapper.hide();

                // Show filters based on report type
                if (reportType === "Sales") {
                    frappe.query_report.get_filter("cost_center").$wrapper.show();
                    frappe.query_report.get_filter("customer").$wrapper.show();
                } else if (reportType === "Purchase") {
                    frappe.query_report.get_filter("supplier").$wrapper.show();
                    frappe.query_report.get_filter("cost_center").$wrapper.show();
                } else if (reportType === "Stock") {
                    // frappe.query_report.get_filter("customer").$wrapper.show();
                    frappe.query_report.get_filter("warehouse").$wrapper.show();
                } else if (reportType === "Balances") {
                    frappe.query_report.get_filter("cost_center").$wrapper.show();
                }
                // var reportType = frappe.query_report.get_filter_value("report_type");
                // if (reportType === "Sales") {
                //     frappe.query_report.get_filter("supplier").$wrapper.hide();
                //     frappe.query_report.get_filter("warehouse").$wrapper.hide();
                // } else {
                //     frappe.query_report.get_filter("supplier").$wrapper.show();
                //     frappe.query_report.get_filter("warehouse").$wrapper.show();
                // }
                
                // if (reportType === "Calculation") {
                //     frappe.query_report.get_filter("supplier").$wrapper.hide();
                //     frappe.query_report.get_filter("customer").$wrapper.hide();
                //     frappe.query_report.get_filter("cost_center").$wrapper.hide();
                // } else {
                //     frappe.query_report.get_filter("supplier").$wrapper.show();
                //     frappe.query_report.get_filter("customer").$wrapper.show();
                //     frappe.query_report.get_filter("cost_center").$wrapper.show();
                // }
                // if (reportType === "Balances") {
                //     frappe.query_report.get_filter("supplier").$wrapper.hide();
                //     frappe.query_report.get_filter("customer").$wrapper.hide();
                //     frappe.query_report.get_filter("warehouse").$wrapper.hide();
                // } else {
                //     frappe.query_report.get_filter("supplier").$wrapper.show();
                //     frappe.query_report.get_filter("customer").$wrapper.show();
                //     frappe.query_report.get_filter("warehouse").$wrapper.show();
                // }

                // if (reportType === "Purchase") {
                //     frappe.query_report.get_filter("customer").$wrapper.hide();
                //     frappe.query_report.get_filter("warehouse").$wrapper.hide();
                // } else {
                //     frappe.query_report.get_filter("customer").$wrapper.show();
                //     frappe.query_report.get_filter("warehouse").$wrapper.show();
                // }
            }
        }
    ]
};



// if (reportType === "Sales" || reportType === "Calculation" || reportType === "Balances") {
//     frappe.query_report.get_filter("supplier").$wrapper.hide();
// } else {
//     frappe.query_report.get_filter("supplier").$wrapper.show();
// }



// frappe.query_reports["Daily Activity"] = {
// 	filters: [
// 		{
// 			fieldname: "from_date",
// 			label: __("From Date"),
// 			fieldtype: "Date",
// 			default: frappe.datetime.get_today(),
// 			reqd: 1
// 		},
// 		{
// 			fieldname: "to_date",
// 			label: __("To Date"),
// 			fieldtype: "Date",
// 			default: frappe.datetime.get_today(),
// 			reqd: 1
// 		},
// 		{
// 			fieldname: "company",
// 			label: __("Company"),
// 			fieldtype: "Link",
// 			options: "Company",
// 			default: frappe.defaults.get_user_default("Company"),
// 		},
// 		// {
// 		// 	fieldname: "supplier",
// 		// 	label: __("Supplier"),
// 		// 	fieldtype: "Link",
// 		// 	options: "Supplier",
// 		// },
// 		{
// 			fieldname: "customer",
// 			label: __("Customer"),
// 			fieldtype: "Link",
// 			options: "Customer",
// 		},
// 		{
// 			fieldname: "report_type",
// 			label: __("Report Type"),
// 			fieldtype: "Select",
// 			options: "\nSales\nPurchase\nCalculation",
// 			default: "Sales",
// 			reqd: 1
// 		}
// 	]
// };




// frappe.query_reports["Daily Activity"] = {
// 	"filters": [

// 	]
// };
