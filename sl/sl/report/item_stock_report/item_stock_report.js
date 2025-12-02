// Copyright (c) 2023, hammad and contributors
// For license information, please see license.txt
/* eslint-disable */

frappe.query_reports["Item Stock Report"] = {
	"filters": [
		{
			"fieldname":"company",
			"label": __("Company"),
			"fieldtype": "Link",
			"options": "Company",
			"default": frappe.defaults.get_user_default("Company"),
			"reqd": 1
		},
		{
			"fieldname":"item_code",
			"label": __("Item"),
			"fieldtype": "Link",
			"options": "Item",
			// "default": frappe.defaults.get_user_default("Company"),
			// "reqd": 1
		},

	]
};
