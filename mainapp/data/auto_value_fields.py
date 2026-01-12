
from datetime import datetime


signecher_date_fields = [
    {
    "VBA-21-526EZ-ARE" : "date_signed_month_33b",
    "vba-21-4138-are" : "date_signed_month",
    "VBA-21-0966-ARE" : "date_signed_month",
    "vba-20-0995-are" : "25b_date_signed_month",
    "vba-21-0781-are" : "16b_date_signed_month",
    "_type": "month"
    },
    
    { 
    "VBA-21-526EZ-ARE" : "date_signed_day_33b",
    "vba-21-4138-are" : "date_signed_day",
    "VBA-21-0966-ARE" : "date_signed_day",
    "vba-20-0995-are" : "25b_date_signed_day",
    "vba-21-0781-are" : "16b_date_signed_day",
    "_type": "day"
    },

    {
    "VBA-21-526EZ-ARE" : "date_signed_year_33b",
    "vba-21-4138-are" : "date_signed_year",
    
    "VBA-21-0966-ARE" : "date_signed_year",
    
    "vba-20-0995-are" : "25b_date_signed_year",
    "vba-21-0781-are" : "16b_date_signed_year",
    "_type": "year"
    }
]    


date_and_month_fields = [
    "veterans_dob_month",
    "veterans_dob_day",
    "location_from_month",
    "location_to_month",
    "location_from_month2",
    "location_to_month2",
    "when_were_you_exposed_from_month",
    "when_were_you_exposed_to_month",
    "most_recent_active_service_month_3",
    "most_recent_active_service_day_3",
    "most_recent_active_service_exit_date_month",
    "most_recent_active_service_exit_date_day",
    "from_month_4",
    "from_day_4",
    "to_month_4",
    "to_day_4",
    "from_month_5",
    "from_day_5",
    "to_month_5",
    "to_day_5",
    "activation_month_6",
    "activation_day_6",
    "anticipated_month_7",
    "anticipated_day_7",
    "activation_day_7",
    "confinement_month_8",
    "confinement_day_8",
    "confinement_month_9",
    "confinement_day_9",
    "confinement_month_10",
    "confinement_day_10",
    "confinement_month_11",
    "confinement_day_11",
    "date_of_treatment_month1",
    "date_of_treatment_month2",
    "date_of_treatment_month3",
    "dates_the_traumatic_events_occured_month_number_1",
    "dates_the_traumatic_events_occured_month_number_2",
    "dates_the_traumatic_events_occured_month_number_3",
    "dates_the_traumatic_events_occured_month_number_4",
    "dates_the_traumatic_events_occured_month_number_5",
    "dates_the_traumatic_events_occured_month_number_6",
]

ai_genareted_fields = [
    {
    "vba-21-4138-are" : ["section_ii_remarks_the_following_statement_is_made_in_connection_with_a_claim_for_benefits_in_the_case_of_the_abovenamed_veteranbeneficiaryrow1", "section_ii_remarks_continued_the_following_statement_is_made_in_connection_with_a_claim_for_benefits_in_the_case_of_the_abovenamed_veteranbeneficiaryrow1"],
    "_type": "naretion",
    "char_limit": [2500, 5000],
    }
]

static_fields = [
    {
    "pdf_name": "VBA-21-526EZ-ARE",
     "field_name": "THE_TYPE_OF_CLAIM_PROGRAM_PROCESS_FDC_PROGRAM",
    "value": "On"
    },
    {
    "pdf_name": "VBA-21-526EZ-ARE",
    "field_name": "email_address_agree",
    "value": "On"
    },
    {
    "pdf_name": "VBA-21-0966-ARE",
    "field_name": "I_agree_to_receive_electronic_correspondence_from_VA_in_regards_to_my_claim",
    "value": "On"
    },
    {
    "pdf_name": "VBA-21-0966-ARE",
    "field_name": "compensation",
    "value": "On"
    },
    {
    "pdf_name": "vba-21-0781-are",
    "field_name": "consent_04",
    "value": "On"
    },
    {
    "pdf_name": "vba-20-0995-are",
    "field_name": "benefit_type_COMPENSATION",
    "value": "On"
    },
    {
    "pdf_name": "vba-20-0995-are",
    "field_name": "i_certify_that_yes",
    "value": "On"
    },
    {
    "pdf_name": "vba-20-0995-are",
    "field_name": "not_applicable_consent",
    "value": "On"
    }
]


signecher_fields = {
    "VBA-21-526EZ-ARE" : "veteranservice_member_signature_required",
    "vba-21-0781-are" : "16a_veteran_service_members_signature",
    "vba-21-4138-are":"signature_of_veteran_beneficiary_required",
    "VBA-21-0966-ARE":"signature_of_veteran_agent",
    }



current_disability_fields = [
    "current_disabilityiesrow1",
    "current_disabilityiesrow2",
    "current_disabilityiesrow3",
    "current_disabilityiesrow4",
    "current_disabilityiesrow5",
    "current_disabilityiesrow6",
    "current_disabilityiesrow7",
    "current_disabilityiesrow8",
    "current_disabilityiesrow9",
    "current_disabilityiesrow10",
    "current_disabilityiesrow11",
    "current_disabilityiesrow12",
    "current_disabilityiesrow13",
    "current_disabilityiesrow14",
    "current_disabilityiesrow15",
]


check_disability_fields_values = [
    "sinusitis",
    "rhinitis",
    "cancer",
]


exposure_information_fields = [
"did_you_serve_gulf_war_hazard_location_yes",
"did_you_serve_gulf_war_hazard_location_no",
"location_from_month",
"location_from_year",
"location_to_month",
"location_to_year",
"herbicide_yes",
"herbicide_no",
"please_list_other_locations_where_you_served_if_not_listed_above",
"location_from_month2",
"location_from_year2",
"location_to_month2",
"location_to_year2",
"been_exposed_asbestos",
"been_exposed_mustard_gas",
"been_exposed_radiation",
"been_exposed_shad",
"been_exposed_military_occupational_specialty",
"been_exposed_contaminated_water",
"been_exposed_other",
"other_specify_3",
"when_were_you_exposed_from_month",
"when_were_you_exposed_from_year",
"when_were_you_exposed_to_month",
"when_were_you_exposed_to_year",
"15e_if_you_were_exposed_multiple_times_please_provide_all_additional_dates_and_locations_of_potential_exposure"
]



yes_no_fields = {
"currently_homeless_yes": "currently_homeless_no",
"risk_of_becoming_homeless_yes": "risk_of_becoming_homeless_no",
"did_you_serve_gulf_war_hazard_location_yes": "did_you_serve_gulf_war_hazard_location_no",
"herbicide_yes": "herbicide_no",
"serve_under_another_name_yes": "serve_under_another_name_no",
"did_you_serve_since_9112001_yes": "did_you_serve_since_9112001_no",
"the_reserves_or_national_guard_yes": "the_reserves_or_national_guard_no",
"21f_training_pay_yes": "21f_training_pay_no",
"22a_reserves_2_yes": "22a_reserves_2_no",
"prisoner_of_war_yes": "prisoner_of_war_no",
"was_an_official_report_field_YES": "was_an_official_report_field_NO"
}

def change_no_to_yes(key, value):
    """
    Change 'No' value to 'Yes' for certain yes/no fields.
    
    """
    temp_key = yes_no_fields.get(key, "")
    if temp_key:
        return temp_key, "On"
    return key, value



# "VBA-21-526EZ-ARE": "are_you_claiming_no",
def check_are_you_claiming(template):
    """ 
    Check if the user is claiming 'No' then remove value this section. 
    """
    temp_template = template.copy()
    tmp_bool = False
    pdf_name = "VBA-21-526EZ-ARE"
    current_disability_fields_values = current_disability_fields.copy()
    print("current_disability_fields_values: ", current_disability_fields_values)
    for value in current_disability_fields_values:
        value_to_check = temp_template.get(pdf_name, {}).get(value, "")
        print("value_to_check: ", value_to_check)
        if value_to_check.lower() in check_disability_fields_values:
            tmp_bool = True
            break
    
    if tmp_bool:
        temp_template["VBA-21-526EZ-ARE"]["are_you_claiming_yes"] = "On"
    else:
        temp_template["VBA-21-526EZ-ARE"]["are_you_claiming_no"] = "On"
        for field in exposure_information_fields:
            temp_template["VBA-21-526EZ-ARE"][field] = ""
    return temp_template





def static_checkbox_fields(template):
    """ 
    Fill static checkbox fields with "On" value. 
    """
    temp_template = template.copy()
    for item in static_fields:
        value = item.get("value", "")
        pdf_name = item.get("pdf_name", "")
        field_name = item.get("field_name", "")

        if not (pdf_name in temp_template and field_name in temp_template[pdf_name]):
            continue

        if value:
            temp_template[pdf_name][field_name] = value
    return temp_template


def check_PTSD(frontend_data):
    """ 
    Check if the user has PTSD and return appropriate value. 
    """
    items = current_disability_fields
    b = False
    data = frontend_data.get("VBA-21-526EZ-ARE", {})
    for pdf_field in items:
        value = data.get(pdf_field, "")
        if value.lower() == "ptsd" or value == "PTSD":
            b = True
            break
    return b



# Auto value field filling function (main helper function)
def auto_value_field(temp_template, summary=None):
    """ Auto fill certain fields with predefined values like current date etc. """

    datetime_now = datetime.now()
    # SIGNED DATE AUTO FILLING
    for items in signecher_date_fields:
        _type = items["_type"]
        if _type == "day":
            value = str(datetime_now.day)
            if len(value) == 1:
                value = "0" + value
        elif _type == "month":
            value = str(datetime_now.month)
            if len(value) == 1:
                value = "0" + value
        elif _type == "year":
            value = str(datetime_now.year)

        for pdf_name, field_name in items.items():
            if pdf_name in temp_template and pdf_name != "_type" and pdf_name != "char_limit":
                if field_name in temp_template[pdf_name]:
                    temp_template[pdf_name][field_name] = value



    # AI GENERATED FIELDS AUTO FILLING
    for items in ai_genareted_fields:
        _type = items["_type"]
        if _type == "naretion":
            value = summary if summary else ""
        
        add_value = "This statement is in support of VA Form 21-0781 for PTSD, depression, and anxiety."
        value = add_value + "\n\n" + value

        for pdf_name, field_name in items.items():
            if pdf_name in temp_template and pdf_name != "_type" and pdf_name != "char_limit":
                if isinstance(field_name, list):

                    for single_field in field_name:
                        if single_field in temp_template[pdf_name]:
                            char_limit = items.get("char_limit", [])
                            
                            if char_limit:
                                limit_index = field_name.index(single_field)

                                if limit_index < len(char_limit):
                                    set_value = value[:char_limit[limit_index]]
                                    last_space = set_value.rfind('\n')
                                    if last_space != -1:
                                        set_value = set_value[:last_space]

                                    value = value[char_limit[limit_index]+1:]
                                else:
                                    set_value = value

                            # temp_template value assignment
                            temp_template[pdf_name][single_field] = set_value
                else:
                    if field_name in temp_template[pdf_name]:
                        temp_template[pdf_name][field_name] = value


    return temp_template




def date_and_month_value_formating(key, value):
    """ Format date and month fields to ensure two-digit representation. """
    if key in date_and_month_fields:
        try:
           
            if value in ["1", "2", "3", "4", "5", "6", "7", "8", "9"]:
                int_value = int(value)
                return "0" + str(int_value)
            elif value == "0":
                return "01"
            else:
                return value
        except ValueError:
            return value
    return value