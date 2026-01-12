
from datetime import datetime
import json
from mainapp.data.auto_value_fields import *
from mainapp.data.cm_data import cm_json_data
from mainapp.data.template import FORM_TEMPLATES




# Checkbox value formatting (main helper function)
def checkbox_value_formating(value):
    """ Format checkbox value to "On" or "" based on input. """
    if value in ["true", "True", "on", "On", "YES", "Yes", "yes", "Y", "y", True]:
        return "On"
    else:
        return ""





# Main function to create template with values
def create_template_value_fields(frontend_data, summary=None):
    """ 
    Create a template with values filled in based on frontend data and configuration mapping. 
    """
    temp_template = FORM_TEMPLATES.copy()
    cm_data = cm_json_data.copy()

    for key, value in frontend_data.items():

            # Handle "No" values by converting them to "Yes" for specific fields
            if value in ["No", "no", "NO", False, "False", "false", "off", "Off", "OFF"]:
                # frontend_data.pop(key)
                key, value = change_no_to_yes(key, value)
                entry = cm_data.get(key, {})
            else:
                value = date_and_month_value_formating(key, value)
                entry = cm_data.get(key, {})
            
            # Special handling for middle name to only take the first character
            if key == "veteran_service_member_middle_mname":
                value = value[:1]
                print("Middle name after removing first character: ", value)

            if not isinstance(entry, dict):
                entry = {}
            _types = entry.get("_types", "str")
            
            for pdf_number, pdf_field in entry.items():
                if pdf_number == "_types":
                    continue
                
                if type(pdf_field) == list:
                    for single_field in pdf_field:
                        if single_field in temp_template[pdf_number]:
                            if _types == "str":
                                temp_template[pdf_number][single_field] = value
                            elif _types == "checkbox":
                                checkbox_value = checkbox_value_formating(value)
                                temp_template[pdf_number][single_field] = checkbox_value
                            elif _types == "signature":
                                temp_template[pdf_number][single_field] = ""
                            else:
                                temp_template[pdf_number][single_field] = ""

                else:
                    # ensure the target page/dict exists
                    if pdf_number not in temp_template or not isinstance(temp_template[pdf_number], dict):
                        temp_template[pdf_number] = {}

                    if _types == "str":
                        temp_template[pdf_number][pdf_field] = value
                    
                    elif _types == "checkbox":
                        # Apply value filtering
                        checkbox_value = checkbox_value_formating(value)
                        temp_template[pdf_number][pdf_field] = checkbox_value
                    
                    elif _types == "signature":
                        temp_template[pdf_number][pdf_field] = ""
                    else:
                        temp_template[pdf_number][pdf_field] = ""
                    
                    if key == "place_of_last_or_anticipated_separation_1" and len(value) > 15:
                        temp_template[pdf_number]["anticipated_separation_2"] = value[15:]
                

    # Auto fill certain fields
    temp_template = auto_value_field(temp_template, summary)
    temp_template = check_are_you_claiming(temp_template)
    final_template = static_checkbox_fields(temp_template)

    # Save the final template to a JSON file (filled_template.json)
    with open("filled_template.json", "w", encoding="utf-8") as f:
        json.dump(final_template, f, ensure_ascii=False, indent=2)
        
    return final_template


