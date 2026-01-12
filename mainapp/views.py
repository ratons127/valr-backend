from datetime import datetime
from django.shortcuts import get_object_or_404
from mainapp.utils import send_fax_received_email_to_admins, send_va_form_status_email_to_user
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status

from dashboard.models import ActivityLog
from mainapp.make_template import create_template_value_fields
from .models import *
from .serializers import *
import json
import os
from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.conf import settings
from pdfrw import PdfReader, PdfWriter
from PyPDF2 import PdfReader, PdfWriter
from PyPDF2.generic import NameObject, BooleanObject
from mainapp.data.auto_value_fields import check_PTSD
from mainapp.main_brain import generate_notation
import traceback
import io
import base64
import fitz
import sys
import os
import warnings
from django.core.files import File
import logging
from PIL import Image
import re
import json
from django.core.files.base import ContentFile
import sys
import warnings



# Suppress MuPDF warnings and errors for widget appearance streams
class SuppressMuPDFErrors:
    """Context manager to suppress MuPDF widget appearance stream errors"""
    def __enter__(self):
        self.old_stderr = sys.stderr
        self.old_stdout = sys.stdout
        sys.stderr = open(os.devnull, 'w')
        sys.stdout = open(os.devnull, 'w')
        warnings.filterwarnings('ignore')
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        sys.stderr.close()
        sys.stdout.close()
        sys.stderr = self.old_stderr
        sys.stdout = self.old_stdout
        warnings.resetwarnings()




def save_temp_frontend_data(data):
    """ 
    Save the frontend data to a temporary file for debugging. 
    """
    import json
    temp_file_path = "temp_frontend_data.json"
    try:
        with open(temp_file_path, "w") as f:
            json.dump(data, f, indent=4)
        logger.info(f"✅ Frontend data saved to {temp_file_path}")
    except Exception as e:
        logger.error(f"❌ Failed to save frontend data: {str(e)}")



@api_view(['POST'])
@permission_classes([IsAuthenticated])
def submit_va_form(request):
    data = request.data.copy()
    data['user'] = request.user.id

    # Handle stringified JSON if necessary
    extra_data = data.get('extra_data')
    if isinstance(extra_data, str):
        try:
            data['extra_data'] = json.loads(extra_data)
        except json.JSONDecodeError:
            logger.error("Invalid JSON in extra_data")
            return Response({'error': 'Invalid JSON in extra_data'}, status=400)

    serializer = VaFormSerializer(data=data, files=request.FILES)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)



@api_view(['GET'])
@permission_classes([IsAuthenticated])
def va_form_list(request):
        va_forms = VaForm.objects.all()
        serializer = VaFormSerializer(va_forms, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    
    

@api_view(['PATCH'])
@permission_classes([IsAuthenticated])
def update_va_form_status(request, form_id):
    vaform = get_object_or_404(VaForm, id=form_id)

    new_status = request.data.get('status')
    if new_status not in dict(VaForm.STATUS_CHOICES):
        return Response({'detail': 'Invalid status.'}, status=status.HTTP_400_BAD_REQUEST)

    vaform.status = new_status
    vaform.save()
    return Response({
        'detail': 'Status updated successfully.',
        'status': vaform.status
    })


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def delete_va_form(request, form_id):
    vaform = get_object_or_404(VaForm, id=form_id, user=request.user)
    vaform.delete()
    return Response({'detail': 'VA Form deleted successfully.'}, status=status.HTTP_204_NO_CONTENT)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def other_document_list(request):
    other_documents = OtherDocument.objects.filter(user=request.user)
    serializer = OtherDocumentSerializer(other_documents, many=True)
    return Response(serializer.data, status=status.HTTP_200_OK)








# Setup logging
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)
from django.core.files import File
import io

def is_base64(s):
    if not isinstance(s, str):
        logger.debug(f"Invalid base64 input: {s} (type: {type(s)})")
        return False
    if not s.strip():
        logger.debug(f"Empty base64 input: {s}")
        return False
    base64_pattern = r'^[A-Za-z0-9+/=]+$'
    try:
        match = re.match(base64_pattern, s)
        if not match:
            logger.debug(f"Base64 pattern mismatch: {s}")
            return False
        return len(s) % 4 == 0
    except Exception as e:
        logger.error(f"Error in is_base64 for input {s}: {str(e)}")
        return False



def dsys(b_text):
    try:
        if not is_base64(b_text):
            logger.debug(f"Skipping base64 decode for non-base64 input: {b_text}")
            return b_text
        decoded_bytes = base64.b64decode(b_text)
        logger.debug(f"Decoded bytes length: {len(decoded_bytes)}")
        try:
            decoded_str = decoded_bytes.decode('utf-8')
            logger.debug(f"Successfully decoded base64: {b_text} -> {decoded_str}")
            return decoded_str
        except UnicodeDecodeError:
            logger.warning(f"Non-UTF-8 base64 decoded bytes: {decoded_bytes}")
            return decoded_bytes  # Return bytes if not utf-8
    except Exception as e:
        logger.error(f"Base64 decode error for {b_text}: {str(e)}")
        return b_text



import base64
import io
import re
from PIL import Image

def clean_base64_string(base64_string):
    """Clean and fix base64 string for proper decoding"""
    if not base64_string:
        return base64_string
    
    try:
        # Strip whitespace
        clean_string = base64_string.strip()
        
        # Remove data URL prefix if present
        if clean_string.startswith('data:'):
            clean_string = clean_string.split(',', 1)[1] if ',' in clean_string else clean_string
        
        # Ensure proper padding for base64 (must be multiple of 4)
        missing_padding = len(clean_string) % 4
        if missing_padding:
            clean_string += '=' * (4 - missing_padding)
        
        # Test decode to ensure it's valid
        base64.b64decode(clean_string)
        return clean_string
        
    except Exception as e:
        logger.error(f"Failed to clean base64 string: {str(e)}")
        return base64_string  # Return original if cleaning fails


def decode_base64_image(base64_string):
    try:
        # Clean the base64 string first
        cleaned_base64 = clean_base64_string(base64_string)
        
        if cleaned_base64.startswith("data:image"):
            cleaned_base64 = re.sub(r"^data:image\/\w+;base64,", "", cleaned_base64)
        elif "," in cleaned_base64:
            cleaned_base64 = cleaned_base64.split(",")[1]

        image_data = base64.b64decode(cleaned_base64)
        image = Image.open(io.BytesIO(image_data))
        image.load()  # Load fully to ensure it's not broken
        return image
    except Exception as e:
        logger.error(f"❌ decode_base64_image failed: {e}")
        return None


def add_image_to_pdf(input_pdf, output_pdf, image, field_rect):
    """Overlay an image on a PDF at the specified rectangle using PyMuPDF."""
    try:
        doc = fitz.open(input_pdf)
        page = doc[0]  # Assume signature is on the first page
        # Convert PIL Image to bytes
        img_byte_arr = io.BytesIO()
        image.save(img_byte_arr, format='PNG')
        img_byte_arr = img_byte_arr.getvalue()
        # Insert image at the specified rectangle
        page.insert_image(
            fitz.Rect(field_rect['x'], field_rect['y'], field_rect['x'] + field_rect['width'], field_rect['y'] + field_rect['height']),
            stream=img_byte_arr
        )
        doc.save(output_pdf, incremental=True)
        doc.close()
        logger.info(f"Added image to PDF at {output_pdf}")
    except Exception as e:
        logger.error(f"Failed to add image to PDF: {str(e)}")


# def add_image_to_pdf(input_pdf, output_pdf, image, field_rect):
#     try:
#         doc = fitz.open(input_pdf)
#         page = doc[0]  # Use correct page if known
#         img_byte_arr = io.BytesIO()
#         image.save(img_byte_arr, format='PNG')
#         img_byte_arr = img_byte_arr.getvalue()
        
#         rect = fitz.Rect(
#             float(field_rect['x']),
#             float(field_rect['y']),
#             float(field_rect['x']) + float(field_rect['width']),
#             float(field_rect['y']) + float(field_rect['height']),
#         )

#         page.insert_image(rect, stream=img_byte_arr)
#         doc.save(output_pdf)
#         doc.close()
#         logger.info(f"Added image to PDF at {output_pdf}")
#     except Exception as e:
#         logger.error(f"Failed to add image to PDF: {str(e)}")





def is_base64(s):
    try:
        if s.startswith("data:image"):
            s = s.split(",")[1]
        base64.b64decode(s, validate=True)
        return True
    except Exception:
        return False



import os
import fitz

def flatten_pdf(input_path, output_path):
    if not os.path.exists(input_path):
        raise FileNotFoundError(f"[flatten_pdf] Input file not found: {input_path}")

    try:
        doc = fitz.open(input_path)

        for page in doc:
            try:
                # Clean contents with error suppression
                page.clean_contents()
                page.wrap_contents()  # Optional: ensures everything is inside the content stream
                
                # Fix form widgets appearance stream issues
                widgets = page.widgets()
                if widgets:
                    for widget in widgets:
                        try:
                            # Attempt to fix widget appearance stream issues
                            if hasattr(widget, 'update'):
                                widget.update()
                        except Exception as widget_error:
                            # Suppress widget appearance stream errors
                            logger.debug(f"Widget appearance stream issue suppressed: {str(widget_error)}")
                            continue
                            
            except Exception as page_error:
                logger.debug(f"Page processing issue suppressed: {str(page_error)}")
                continue

        # Save with error suppression
        doc.save(output_path, deflate=True)
        doc.close()
        
    except Exception as e:
        logger.error(f"Critical error in flatten_pdf: {str(e)}")
        # Fallback: try basic copy if flattening fails
        try:
            import shutil
            shutil.copy2(input_path, output_path)
            logger.warning("Used fallback file copy due to flattening error")
        except Exception as fallback_error:
            logger.error(f"Fallback copy also failed: {str(fallback_error)}")
            raise e




import os



def generate_pdf(data, user, previous_claim):
    try:
        pdf_files = {
            'VBA-21-526EZ-ARE.pdf': 'VBA-21-526EZ-ARE',
            'vba-21-0781-are.pdf': 'vba-21-0781-are',
            'vba-20-0995-are.pdf': 'vba-20-0995-are',
            'VBA-21-4138-ARE.pdf': 'vba-21-4138-are',
            'VBA-21-0966-ARE.pdf': 'VBA-21-0966-ARE',
        }
        # check PTSD condition
        if not check_PTSD(data):
            pdf_files.pop('vba-21-0781-are.pdf', None)  # Remove PTSD form if not applicable

        if not (previous_claim in [True, 'True', 'true', "Yes", "yes", "On"]):
            pdf_files.pop('vba-20-0995-are.pdf', None)  # Remove previous claim form if not applicable

        for key, value in data.items():
            if isinstance(value, dict):
                logger.info(f"Key '{key}' contains {len(value)} fields: {list(value.keys())[:10]}...")  # Show first 10
            else:
                logger.info(f"Key '{key}' has value type: {type(value)}")
        logger.info("=== END DATA STRUCTURE ===\n")
        
        

        image_fields = [
            'veteran_claimant_signature',
            'signature_of_veteran_agent',
            "16a_veteran_service_members_signature",
            'veteranservice_member_signature_required',
            'signature_of_veteran_beneficiary_required',
        ]

        date_ = datetime.now().date()
        month_ = datetime.now().month
        year_ = datetime.now().year
        signature_data = {
            'veteran_claimant_signature': {"25b_date_signed_year": year_, "25b_date_signed_day": date_.day, "25b_date_signed_month": month_},
            "16a_veteran_service_members_signature": {"16b_date_signed_year": year_, "16b_date_signed_day": date_.day, "16b_date_signed_month": month_},
            'veteranservice_member_signature_required': {"date_signed_year_33b": year_, "date_signed_day_33b": date_.day, "date_signed_month_33b": month_},
            'signature_of_veteran_beneficiary_required': {"date_signed_year": year_, "date_signed_day": date_.day, "date_signed_month": month_},
            'signature_of_veteran_agent': {"date_signed_year": year_, "date_signed_day": date_.day, "date_signed_month": month_},
        }

        # Get PDF directory path with fallbacks
        pdf_dir = None
        if hasattr(settings, 'STATICFILES_DIRS') and settings.STATICFILES_DIRS:
            pdf_dir = os.path.join(settings.STATICFILES_DIRS[0], 'pdfs')
        if not pdf_dir or not os.path.exists(pdf_dir):
            # Fallback to project root/static/pdfs
            pdf_dir = os.path.join(settings.BASE_DIR, 'static', 'pdfs')
        if not os.path.exists(pdf_dir):
            logger.error(f"PDF directory not found at {pdf_dir}")
            return {"error": "PDF templates directory not found"}, 500

        # Rest of your existing code...
        ssn = data.get('VBA-21-526EZ-ARE.pdf', {}).get('VA_File_Number[0]', 'unknown_veteran')
        if ssn in ("Information Not Provided", "No Value", "", None):
            first_name = data.get('VBA-21-526EZ-ARE.pdf', {}).get('Veteran_Service_Member_First_Name[0]', 'Unknown')
            last_name = data.get('VBA-21-526EZ-ARE.pdf', {}).get('Veteran_Service_Member_Last_Name[0]', 'Unknown')
            ssn = f"{first_name}_{last_name}" if first_name and last_name else "unknown_veteran"

        generated_pdfs = []
        saved_date = VaForm.objects.create(user=user)

        for pdf_name, data_key in pdf_files.items():
            try:
                
                logger.info(f"Processing PDF: {pdf_name}")
                field_mapping = data.get(data_key, {})
                if not field_mapping:
                    logger.warning(f"Skipping {pdf_name}: No data provided")
                    continue

                # Use the pdf_dir we determined above
                input_pdf = os.path.join(pdf_dir, pdf_name)
                if not os.path.exists(input_pdf):
                    # Try case-insensitive search
                    for fname in os.listdir(pdf_dir):
                        if fname.lower() == pdf_name.lower():
                            input_pdf = os.path.join(pdf_dir, fname)
                            break
                    if not os.path.exists(input_pdf):
                        logger.error(f"PDF template not found: {pdf_name}")
                        continue

                input_pdf = os.path.join(settings.STATICFILES_DIRS[0], 'pdfs', pdf_name)
                # Try case-insensitive fallback
                if not os.path.exists(input_pdf):
                    pdf_dir = os.path.join(settings.STATICFILES_DIRS[0], 'pdfs')
                    for fname in os.listdir(pdf_dir):
                        if fname.lower() == pdf_name.lower():
                            input_pdf = os.path.join(pdf_dir, fname)
                            logger.info(f"Found case-insensitive match for {pdf_name}: {fname}")
                            break
                if not os.path.exists(input_pdf):
                    logger.error(f"Input PDF {pdf_name} not found at {input_pdf}")
                    continue
                
                # Generate timestamp for unique filenames
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

                 # Update the output filename and temp_pdf filename generation
                output_filename = f'{timestamp}_{pdf_name}'
                output_pdf = os.path.join(settings.MEDIA_ROOT, output_filename)
                temp_pdf = os.path.join(settings.MEDIA_ROOT, f'temp_{timestamp}_{pdf_name}')

                reader = PdfReader(input_pdf)
                writer = PdfWriter()

                # Get valid AcroForm field names and their types
                valid_fields = {}
                if reader.get_fields():
                    for field_name, field_obj in reader.get_fields().items():
                        valid_fields[field_name] = field_obj.get('/FT', 'Unknown')
                
                # Debug logging - show all available fields and incoming data
                logger.info(f"=== PDF: {pdf_name} ===")
                logger.info(f"Total available fields in PDF: {len(valid_fields)}")
                logger.info(f"Available fields: {list(valid_fields.keys())}")
                logger.info(f"Incoming data keys: {list(field_mapping.keys())}")
                
                # Check which fields match
                matching_fields = set(valid_fields.keys()).intersection(set(field_mapping.keys()))
                missing_in_pdf = set(field_mapping.keys()) - set(valid_fields.keys())
                missing_in_data = set(valid_fields.keys()) - set(field_mapping.keys())
                
                logger.info(f"Matching fields: {len(matching_fields)} - {list(matching_fields)}")
                logger.info(f"Fields in data but not in PDF: {len(missing_in_pdf)} - {list(missing_in_pdf)}")
                logger.info(f"Fields in PDF but not in data: {len(missing_in_data)} - {list(missing_in_data)}")
                logger.info(f"=== End {pdf_name} Debug ===\n")

                for page in reader.pages:
                    writer.add_page(page)

                if '/AcroForm' in reader.trailer['/Root']:
                    acro_form = reader.trailer['/Root']['/AcroForm']
                    writer._root_object.update({
                        NameObject('/AcroForm'): writer._add_object(acro_form)
                    })
                    writer._root_object['/AcroForm'].update({
                        NameObject('/NeedAppearances'): BooleanObject(True)
                    })

                # Sanitize field mapping
                sanitized_mapping = {}
                signature_fields = {}
                
                logger.info(f"Processing {len(field_mapping)} input fields for {pdf_name}")
                processed_count = 0
                skipped_count = 0
                
                for key, value in field_mapping.items():
                    logger.debug(f"Processing field: {key} with value: {value} (type: {type(value)})")
                    
                    if (key not in valid_fields) and key not in image_fields:
                        logger.warning(f"❌ Skipping invalid field {key} for {pdf_name} - field not found in PDF")
                        skipped_count += 1
                        continue
                    if (value in ("Information Not Provided", "No Value", "", None)) and key not in image_fields:
                        logger.debug(f"⚠️ Skipping placeholder value for {key}")
                        skipped_count += 1
                        continue
                    try:
                        # Handle signature fields first (check if field is in our signature list)
                        if key in image_fields:
                            try:
                                user_signature_obj = UserSignature.objects.filter(user=user).last()
                                if user_signature_obj and user_signature_obj.signature_image:
                                    signature_fields[key] = user_signature_obj.signature_image

                                    # # Add associated date fields
                                    # date_info = signature_data.get(key, {})
                                    # print(date_info)
                                    # for date_key, date_value in date_info.items():
                                    #     sanitized_mapping[date_key] = date_value
                                    #     print(date_key, date_value)

                              

                                else:
                                    logger.warning(f"⚠️ No signature found for user {user.email}, field '{key}' will be empty")
                                # Skip adding to sanitized_mapping as this will be processed separately
                                processed_count += 1
                                continue
                            except Exception as sig_error:
                                logger.error(f"❌ Error getting signature for field '{key}': {str(sig_error)}")
                                skipped_count += 1
                                continue
                        elif valid_fields[key] == '/Btn':
                            # Handle checkbox/button fields
                            field_obj = reader.get_fields().get(key, {})
                            options = field_obj.get('/Opt', ['/On', '/Off'])
                            checked_value = '/Yes' if '/Yes' in options else '/On'
                            unchecked_value = '/No' if '/No' in options else '/Off'
                            
                            if isinstance(value, bool):
                                sanitized_mapping[key] = checked_value if value else unchecked_value
                            elif isinstance(value, str):
                                value_lower = value.lower().strip()
                                if value_lower in ('selected', 'true', 'on', 'yes', '/on', '/yes', '/1', '1'):
                                    sanitized_mapping[key] = checked_value
                                elif value_lower in ('unselected', 'false', 'off', 'no', '/off', '/no', '0', '/0'):
                                    sanitized_mapping[key] = unchecked_value
                                elif value in ("/On", "/Off", "/Yes", "/No"):
                                    sanitized_mapping[key] = value
                                else:
                                    logger.warning(f"Invalid checkbox value for {key}: {value}, defaulting to unchecked")
                                    sanitized_mapping[key] = unchecked_value
                            else:
                                logger.warning(f"Skipping checkbox {key} with invalid value type: {type(value)}")
                                skipped_count += 1
                                continue
                            logger.debug(f"✅ Processed checkbox field {key}: {sanitized_mapping[key]}")
                            processed_count += 1
                        else:
                            # Handle all other field types (text, etc.)
                            if isinstance(value, str):
                                sanitized_mapping[key] = value
                            elif isinstance(value, (int, float)):
                                sanitized_mapping[key] = str(value)
                            else:
                                sanitized_mapping[key] = str(value) if value is not None else ""
                            logger.debug(f"✅ Processed text field {key}: {sanitized_mapping[key]}")
                            processed_count += 1
                        logger.debug(f"Processed field {key}: {sanitized_mapping[key]}")
                    
                    except Exception as e:
                        logger.error(f"Error processing field {key} with value {value} for {pdf_name}: {str(e)}")
                        skipped_count += 1
                        continue
                
                
                # Debug: Show complete field mapping including date fields
                logger.info(f"📋 Total fields being processed: {len(sanitized_mapping)}")
                logger.info(f"📋 Complete field mapping for {pdf_name}:")
                for field_name, field_value in sanitized_mapping.items():
                    if 'date' in field_name.lower() or 'year' in field_name.lower() or 'month' in field_name.lower() or 'day' in field_name.lower():
                        logger.info(f"   📅 DATE FIELD: {field_name} = {field_value}")
                    else:
                        logger.debug(f"   📝 FIELD: {field_name} = {field_value}")
                
                # Show sample of field values (first 10 for better visibility)
                sample_fields = dict(list(sanitized_mapping.items())[:10])
                logger.info(f"📋 Sample field values: {sample_fields}")

                # Fill non-signature fields
                logger.info(f"🔄 Filling {len(sanitized_mapping)} fields into PDF form...")
                for page in writer.pages:
                    writer.update_page_form_field_values(page, sanitized_mapping)
                logger.info(f"✅ Form fields filled successfully")

                # Save temporary PDF
                with open(temp_pdf, 'wb') as f:
                    writer.write(f)
                logger.info(f"💾 Temporary PDF saved: {temp_pdf}")

                # Import the improved signature function
                from .utils import add_signature_to_pdf_with_pymupdf
    
                # Handle signature fields with images using improved positioning
                if signature_fields:
                    valid_signature_fields = {k: v for k, v in signature_fields.items() if v is not None}
                    if valid_signature_fields:
                        logger.info(f"🖼️ Processing {len(valid_signature_fields)} signature fields: {list(valid_signature_fields.keys())}")
                        
                        # Suppress MuPDF warnings/errors during signature processing and catch exceptions so they don't abort the flow
                        try:
                            with SuppressMuPDFErrors():
                                try:
                                    success = add_signature_to_pdf_with_pymupdf(temp_pdf, output_pdf, valid_signature_fields, reader)
                                except Exception as sig_exc:
                                    logger.error(f"Signature processing raised exception: {str(sig_exc)}\n{traceback.format_exc()}")
                                    success = False
                        except Exception as cm_exc:
                            # If the context manager itself fails for any reason, treat as signature failure
                            logger.error(f"SuppressMuPDFErrors context raised exception: {str(cm_exc)}\n{traceback.format_exc()}")
                            success = False
                        
                        if not success:
                            logger.warning("⚠️ Signature processing failed or was skipped, using PDF without signatures")
                            try:
                                if os.path.exists(temp_pdf):
                                    # Ensure destination does not exist to avoid rename errors
                                    if os.path.exists(output_pdf):
                                        os.remove(output_pdf)
                                    os.rename(temp_pdf, output_pdf)
                            except Exception as rename_exc:
                                logger.error(f"Failed to rename temp PDF to output after signature failure: {str(rename_exc)}\n{traceback.format_exc()}")
                        else:
                            logger.info("✅ Successfully added all signatures to PDF")
                            # Flatten the PDF with error suppression; if flattening fails, fall back to the non-flattened output
                            flattened_pdf = os.path.join(settings.MEDIA_ROOT, f'flattened_{timestamp}_{pdf_name}')
                            try:
                                with SuppressMuPDFErrors():
                                    flatten_pdf(output_pdf, flattened_pdf)
                                # Replace the original with the flattened version if flatten succeeded
                                if os.path.exists(flattened_pdf):
                                    if os.path.exists(output_pdf):
                                        os.remove(output_pdf)
                                    os.rename(flattened_pdf, output_pdf)
                            except Exception as flat_exc:
                                logger.error(f"Flattening failed, keeping unflattened PDF: {str(flat_exc)}\n{traceback.format_exc()}")
                            # Clean up temp file if output exists
                            try:
                                if os.path.exists(temp_pdf) and os.path.exists(output_pdf):
                                    os.remove(temp_pdf)
                            except Exception as cleanup_exc:
                                logger.debug(f"Failed to remove temp file: {str(cleanup_exc)}")

                    else:
                        logger.warning("⚠️ No valid signatures found, saving PDF without signatures")
                        # Flatten the PDF but continue on failure and fallback to temp_pdf
                        flattened_pdf = os.path.join(settings.MEDIA_ROOT, f'flattened_{timestamp}_{pdf_name}')
                        try:
                            with SuppressMuPDFErrors():
                                flatten_pdf(temp_pdf, flattened_pdf)
                            if os.path.exists(flattened_pdf):
                                if os.path.exists(output_pdf):
                                    os.remove(output_pdf)
                                os.rename(flattened_pdf, output_pdf)
                        except Exception as flat_exc:
                            logger.error(f"Flattening of unsigned PDF failed, using temp PDF: {str(flat_exc)}\n{traceback.format_exc()}")
                            try:
                                if os.path.exists(output_pdf):
                                    os.remove(output_pdf)
                                os.rename(temp_pdf, output_pdf)
                            except Exception as rename_exc:
                                logger.error(f"Failed to rename temp PDF to output: {str(rename_exc)}\n{traceback.format_exc()}")
                else:
                    logger.info("ℹ️ No signature fields detected, saving PDF without signatures")
                    # Flatten the PDF but if flattening triggers MuPDF widget errors, fall back to temp file
                    flattened_pdf = os.path.join(settings.MEDIA_ROOT, f'flattened_{timestamp}_{pdf_name}')
                    try:
                        with SuppressMuPDFErrors():
                            flatten_pdf(temp_pdf, flattened_pdf)
                        if os.path.exists(flattened_pdf):
                            if os.path.exists(output_pdf):
                                os.remove(output_pdf)
                            os.rename(flattened_pdf, output_pdf)
                    except Exception as flat_exc:
                        logger.error(f"Flattening of unsigned PDF failed, using temp PDF: {str(flat_exc)}\n{traceback.format_exc()}")
                        try:
                            if os.path.exists(output_pdf):
                                os.remove(output_pdf)
                            os.rename(temp_pdf, output_pdf)
                        except Exception as rename_exc:
                            logger.error(f"Failed to rename temp PDF to output: {str(rename_exc)}\n{traceback.format_exc()}")

                # Save to database
                
                with open(output_pdf, 'rb') as f:
                    pdf_data = f.read()
                pdf_file = File(io.BytesIO(pdf_data), name=output_filename)
                # print("pdf file-----------------", pdf_file, output_filename)
                try:
                    Document.objects.update_or_create(
                        va_form=saved_date,
                        document_type="va",
                        file=output_filename,
                        defaults={'file': pdf_file}
                    )
                    logger.info(f"Saved Document for {output_filename} to database")
                except Exception as e:
                    logger.error(f"Failed to save Document for {output_filename}: {str(e)}")
                    continue


                logger.info(f"Saved PDF {output_filename} to file system for veteran_id {ssn}")

                generated_pdfs.append({
                    "filename": output_filename,
                    "path": f"/media/{os.path.relpath(output_pdf, settings.MEDIA_ROOT)}"
                })
                
            except Exception as e:
                logger.error(f"Failed to process PDF {pdf_name}: {str(e)}\n{traceback.format_exc()}")
                continue
           

        if not generated_pdfs:
            logger.error("No PDFs generated")
            return {"error": "No PDFs generated"}, 500

        logger.info(f"Generated {len(generated_pdfs)} PDFs: {[pdf['filename'] for pdf in generated_pdfs]}")
        return {"pdfs": generated_pdfs, "va_form": saved_date}, 200

    except Exception as e:
        logger.error(f"Error in generate_pdf: {str(e)}\n{traceback.format_exc()}")
        return {"error": str(e)}, 500







# def generate_pdf(data, user):
#     try:
#         # pdf_files = {
#         #     'VBA-21-526EZ-ARE.pdf': 'VBA-21-526EZ-ARE.pdf',
#         #     'vba-21-0781-are.pdf': 'vba-21-0781-are.pdf',
#         #     'vba-20-0995-are.pdf': 'vba-20-0995-are.pdf',
#         #     'VBA-21-0966-ARE.pdf': 'VBA-21-0966-ARE.pdf',
#         #     'VBA-21-4138-ARE.pdf': 'VBA-21-4138-ARE.pdf',
#         # }
#         pdf_files = {
#             'VBA-21-526EZ-ARE.pdf': 'VBA-21-526EZ-ARE',
#             'vba-21-0781-are.pdf': 'vba-21-0781-are',
#             'vba-20-0995-are.pdf': 'vba-20-0995-are',
#             'VBA-21-0966-ARE.pdf': 'VBA-21-0966-ARE',
#             'VBA-21-4138-ARE.pdf': 'vba-21-4138-are',
#         }

#         # Use VA_File_Number or fallback to name-based identifier
#         ssn = data.get('VBA-21-526EZ-ARE.pdf', {}).get('VA_File_Number[0]', 'unknown_veteran')
#         if ssn in ("Information Not Provided", "No Value", "", None):
#             first_name = data.get('VBA-21-526EZ-ARE.pdf', {}).get('Veteran_Service_Member_First_Name[0]', 'Unknown')
#             last_name = data.get('VBA-21-526EZ-ARE.pdf', {}).get('Veteran_Service_Member_Last_Name[0]', 'Unknown')
#             ssn = f"{first_name}_{last_name}" if first_name and last_name else "unknown_veteran"
#         logger.debug(f"Using veteran_id: {ssn}")

#         generated_pdfs = []

#         # Create VaForm instance
#         saved_date = VaForm.objects.create(user=user)
#         logger.info(f"Created VaForm instance for user {user.email} with id {saved_date.id}")

#         # Save discharge_condition and evidenceData as Documents
#         document_data = data.get('document', {})
#         if document_data.get('discharge_condition'):
#             discharge_filename = f'discharge_{ssn}.json'
#             discharge_path = os.path.join(settings.MEDIA_ROOT, discharge_filename)
#             try:
#                 with open(discharge_path, 'w') as f:
#                     json.dump(document_data['discharge_condition'], f)
#                 with open(discharge_path, 'rb') as f:
#                     discharge_file = File(io.BytesIO(f.read()), name=discharge_filename)
#                     Document.objects.update_or_create(
#                         va_form=saved_date,
#                         document_type="discharge_condition",
#                         file=discharge_filename,
#                         defaults={'file': discharge_file}
#                     )
#                     logger.info(f"Saved discharge_condition as Document for {discharge_filename}")
#             except Exception as e:
#                 logger.error(f"Failed to save discharge_condition for {discharge_filename}: {str(e)}")

#         if document_data.get('evidenceData'):
#             evidence_filename = f'evidence_{ssn}.json'
#             evidence_path = os.path.join(settings.MEDIA_ROOT, evidence_filename)
#             try:
#                 with open(evidence_path, 'w') as f:
#                     json.dump(document_data['evidenceData'], f)
#                 with open(evidence_path, 'rb') as f:
#                     evidence_file = File(io.BytesIO(f.read()), name=evidence_filename)
#                     Document.objects.update_or_create(
#                         va_form=saved_date,
#                         document_type="evidenceData",
#                         file=evidence_filename,
#                         defaults={'file': evidence_file}
#                     )
#                     logger.info(f"Saved evidenceData as Document for {evidence_filename}")
#             except Exception as e:
#                 logger.error(f"Failed to save evidenceData for {evidence_filename}: {str(e)}")

#         for pdf_name, data_key in pdf_files.items():
#             try:
#                 logger.info(f"Processing PDF: {pdf_name}")
#                 field_mapping = data.get(data_key, {})
#                 if not field_mapping:
#                     logger.warning(f"Skipping {pdf_name}: No data provided")
#                     continue

#                 input_pdf = os.path.join(settings.STATICFILES_DIRS[0], 'pdfs', pdf_name)
#                 # Try case-insensitive fallback
#                 if not os.path.exists(input_pdf):
#                     pdf_dir = os.path.join(settings.STATICFILES_DIRS[0], 'pdfs')
#                     for fname in os.listdir(pdf_dir):
#                         if fname.lower() == pdf_name.lower():
#                             input_pdf = os.path.join(pdf_dir, fname)
#                             logger.info(f"Found case-insensitive match for {pdf_name}: {fname}")
#                             break
#                 if not os.path.exists(input_pdf):
#                     logger.error(f"Input PDF {pdf_name} not found at {input_pdf}")
#                     continue

#                 output_filename = f'filled_{ssn}_{pdf_name}'
#                 output_pdf = os.path.join(settings.MEDIA_ROOT, output_filename)
#                 temp_pdf = os.path.join(settings.MEDIA_ROOT, f'temp_{ssn}_{pdf_name}')

#                 reader = PdfReader(input_pdf)
#                 writer = PdfWriter()

#                 # Get valid AcroForm field names and their types
#                 valid_fields = {}
#                 if reader.get_fields():
#                     for field_name, field_obj in reader.get_fields().items():
#                         valid_fields[field_name] = field_obj.get('/FT', 'Unknown')
#                 logger.debug(f"Valid fields for {pdf_name}: {list(valid_fields.keys())}")

#                 for page in reader.pages:
#                     writer.add_page(page)

#                 if '/AcroForm' in reader.trailer['/Root']:
#                     acro_form = reader.trailer['/Root']['/AcroForm']
#                     writer._root_object.update({
#                         NameObject('/AcroForm'): writer._add_object(acro_form)
#                     })
#                     writer._root_object['/AcroForm'].update({
#                         NameObject('/NeedAppearances'): BooleanObject(True)
#                     })

#                 # Sanitize field mapping
#                 sanitized_mapping = {}
#                 signature_fields = {}
#                 for key, value in field_mapping.items():
#                     if key not in valid_fields:
#                         logger.warning(f"Skipping invalid field {key} for {pdf_name}")
#                         continue
#                     if value in ("Information Not Provided", "No Value", "", None):
#                         logger.debug(f"Skipping placeholder value for {key}")
#                         continue
#                     try:
#                         if valid_fields[key] == '/Sig' and is_base64(value):
#                             # Handle signature field with base64 image
#                             signature_fields[key] = value
#                             logger.debug(f"Deferred signature field {key} for image processing")
#                         elif valid_fields[key] == '/Btn' and value is True:
#                             sanitized_mapping[key] = '/1'
#                             logger.debug(f"Processed button field {key} with True value: /1")
#                         elif valid_fields[key] == '/Btn' and value is False:
#                             sanitized_mapping[key] = '/Off'
#                             logger.debug(f"Processed button field {key} with False value: /Off")
#                         elif isinstance(value, str):
#                             if is_base64(value):
#                                 sanitized_mapping[key] = value  # Fallback to text if not /Sig
#                             if value in ("Selected", "Unselected"):
#                                 sanitized_mapping[key] = '/1' if value == "Selected" else '/Off'
#                             elif value in ("/Yes", "/No", "/On", "/Off"):
#                                 sanitized_mapping[key] = value
#                             else:
#                                 sanitized_mapping[key] = value
#                         else:
#                             sanitized_mapping[key] = str(value) if value is not None else "N/A"
#                         logger.debug(f"Processed field {key}: {sanitized_mapping[key]}")
#                     except Exception as e:
#                         logger.error(f"Error processing field {key} with value {value} for {pdf_name}: {str(e)}")
#                         continue

#                 logger.info(f"Processed {len(sanitized_mapping)} valid fields and {len(signature_fields)} signature fields for {pdf_name}")

#                 # Fill non-signature fields
#                 for page in writer.pages:
#                     writer.update_page_form_field_values(page, sanitized_mapping)

#                 # Save temporary PDF
#                 with open(temp_pdf, 'wb') as f:
#                     writer.write(f)

#                 # Handle signature fields with images
#                 if signature_fields:
#                     for field_name, base64_string in signature_fields.items():
#                         image = decode_base64_image(base64_string)
#                         if image:
#                             # Get field rectangle (approximate, adjust as needed)
#                             field_rect = {'x': 100, 'y': 100, 'width': 100, 'height': 50}  # Placeholder, replace with actual coordinates
#                             try:
#                                 field_obj = reader.get_fields().get(field_name)
#                                 if field_obj and '/Rect' in field_obj:
#                                     rect = field_obj['/Rect']
#                                     field_rect = {
#                                         'x': rect[0],
#                                         'y': rect[1],
#                                         'width': rect[2] - rect[0],
#                                         'height': rect[3] - rect[1]
#                                     }
#                                 add_image_to_pdf(temp_pdf, output_pdf, image, field_rect)
#                             except Exception as e:
#                                 logger.error(f"Failed to process signature field {field_name}: {str(e)}")
#                                 continue
#                         else:
#                             logger.warning(f"Skipping signature field {field_name}: Invalid image")
#                     if not os.path.exists(output_pdf):
#                         os.rename(temp_pdf, output_pdf)
#                 else:
#                     os.rename(temp_pdf, output_pdf)

#                 # Save to database
#                 with open(output_pdf, 'rb') as f:
#                     pdf_data = f.read()
#                 pdf_file = File(io.BytesIO(pdf_data), name=output_filename)
#                 try:
#                     Document.objects.update_or_create(
#                         va_form=saved_date,
#                         document_type="va",
#                         file=output_filename,
#                         defaults={'file': pdf_file}
#                     )
#                     logger.info(f"Saved Document for {output_filename} to database")
#                 except Exception as e:
#                     logger.error(f"Failed to save Document for {output_filename}: {str(e)}")
#                     continue

#                 logger.info(f"Saved PDF {output_filename} to file system for veteran_id {ssn}")

#                 generated_pdfs.append({
#                     "filename": output_filename,
#                     "path": f"/media/{os.path.relpath(output_pdf, settings.MEDIA_ROOT)}"
#                 })

#             except Exception as e:
#                 logger.error(f"Failed to process PDF {pdf_name}: {str(e)}\n{traceback.format_exc()}")
#                 continue

#         if not generated_pdfs:
#             logger.error("No PDFs generated")
#             return {"error": "No PDFs generated"}, 500

#         logger.info(f"Generated {len(generated_pdfs)} PDFs: {[pdf['filename'] for pdf in generated_pdfs]}")
#         return {"pdfs": generated_pdfs}, 200

#     except Exception as e:
#         logger.error(f"Error in generate_pdf: {str(e)}\n{traceback.format_exc()}")
#         return {"error": str(e)}, 500






# @csrf_exempt
# @api_view(['POST'])
# @permission_classes([IsAuthenticated])
# def submit_form_api(request):
#     if request.method != 'POST':
#         logger.warning("Invalid request method received")
#         return HttpResponse("Invalid request method", status=400)

#     # try:
#     user = request.user

#     body_data = json.loads(request.body)
#     print("main data that coming from the ai", body_data)
#     signature_image = body_data.pop('signatureImage', None)
#     document = body_data.pop('document', None)
#     file = body_data.get('evidenceData', {}).pop('file', None)


#     user_signature, create = UserSignature.objects.get_or_create(user=user)

#     if signature_image: 
#         user_signature.signature_image = signature_image  
#         user_signature.save()
#         logger.info(f"Updated signature for user {user.email}")
#     elif create:
#         user_signature.signature_image = signature_image
#         user_signature.save()
#         logger.info(f"Created new signature record for user {user.email}")

#     if file:
#         try:
#             # Clean and fix base64 string
#             clean_file = clean_base64_string(file)
            
#             pdf_data = base64.b64decode(clean_file)
#             timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
#             file_name = f"other_document_{timestamp}.pdf"
#             pdf_file = ContentFile(pdf_data, name=file_name)

#             save_document = OtherDocument.objects.create(
#                 user=request.user,
#                 document_name=file_name,
#                 file=pdf_file
#             )
#             logger.info(f"Successfully saved other document: {file_name}")
            
#         except Exception as e:
#             logger.error(f"Failed to decode and save file: {str(e)}")
#             # Continue processing even if file save fails


    
#     generate_ai_form = generate_full_va_form(body_data)

#     # Add the 3 items back to body_data
#     if signature_image is not None:
#         body_data['signatureImage'] = signature_image
#     if document is not None:
#         body_data['document'] = document
#     if file is not None:
#         if 'evidenceData' not in body_data or not isinstance(body_data['evidenceData'], dict):
#             body_data['evidenceData'] = {}
#         body_data['evidenceData']['file'] = file

#     pdf_result, status = generate_pdf(generate_ai_form["result_filled"], user)

#     print("status", status, pdf_result)
#     if status != 200:
#         logger.error(f"PDF generation failed: {pdf_result}")

#     # Generate notation
#     notation = generate_notation(body_data)
#     logger.debug(f"Generated notation: {notation}")

#     # Prepare response
#     response_data = {
#         "notation": notation,
#         "pdfs": pdf_result["pdfs"]
#     }

#     log = ActivityLog.objects.create(
#             user=request.user,
#             action=f"Generated VA form for user {request.user.email}",
#             action_type='form_submission'
#         )
#     log.save()
#     logger.info("Successfully processed request")
    
#     # user = request.user
#     # subscribtion = Subscription.object.filter(user = user).last()
#     # subscribtion.status = "free"
#     # subscribtion.save()
#     return HttpResponse(json.dumps(response_data), content_type='application/json', status=200)

#     # except json.JSONDecodeError as e:
#     #     logger.error(f"Invalid JSON data: {str(e)}")
#     #     return HttpResponse(json.dumps({"error": "Invalid JSON data"}), content_type='application/json', status=400)
#     # except Exception as e:
#     #     logger.error(f"Server error: {str(e)}")
#     #     return HttpResponse(json.dumps({"error": f"Server error: {str(e)}"}), content_type='application/json', status=500)
    








@csrf_exempt
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def submit_form_api(request):
    if request.method != 'POST':
        logger.warning("Invalid request method received")
        return HttpResponse("Invalid request method", status=400)

    try:
        user = request.user

        # Prefer DRF-parsed data (handles JSON, form and multipart); fall back to safe parsing of raw body.
        try:
            if hasattr(request, 'data') and request.data:
                try:
                    body_data = request.data if isinstance(request.data, dict) else dict(request.data)
                except Exception:
                    body_data = request.data
            else:
                raw = request.body.decode('utf-8', errors='replace').strip()
                if not raw:
                    body_data = {}
                else:
                    try:
                        body_data = json.loads(raw)
                    except json.JSONDecodeError:
                        import ast
                        try:
                            body_data = ast.literal_eval(raw)
                            if not isinstance(body_data, dict):
                                raise ValueError("Parsed body is not a dict")
                        except Exception as ast_e:
                            logger.error(f"Failed to parse request body as JSON or literal: {ast_e}")
                            return HttpResponse(json.dumps({"error": "Invalid JSON data"}), content_type='application/json', status=400)
        except Exception as e:
            logger.error(f"Unexpected error parsing request body: {e}")
            return HttpResponse(json.dumps({"error": "Invalid request body"}), content_type='application/json', status=400)

        # Normalize to dict if possible
        if not isinstance(body_data, dict):
            try:
                body_data = dict(body_data)
            except Exception:
                body_data = {}


        signature_image = body_data.pop('signatureImage', None)
        document = body_data.pop('document', None)
        evidence_data = body_data.get('evidenceData', None)
        previous_claim = body_data.get('pdf_data', {}).get('previous_claim', False)
        file = body_data.get('pdf_data', {}).get('file', None)
        
        if isinstance(evidence_data, dict):
            file = evidence_data.pop('file', None)
        elif isinstance(evidence_data, str):
            try:
                parsed = json.loads(evidence_data)
                if isinstance(parsed, dict):
                    file = parsed.pop('file', None)
                else:
                    if is_base64(evidence_data):
                        file = evidence_data
            except Exception:
                if is_base64(evidence_data):
                    file = evidence_data

        
        
        notation  = body_data.get("genarate_narration", "")
        if notation == "" or notation is None:
            evidence_data = body_data.get("evidenceData", {})
            if isinstance(evidence_data, dict):
                notation = evidence_data.get("genarate_narration", "")
            if notation == "" or notation is None:
                notation = generate_notation(body_data.get("pdf_data", {}))

        save_temp_frontend_data(body_data.get("pdf_data", {})) # saving frontend data in temp json file (dev purpose)
        print("notetion data------------------", notation) # (dev purpose)


        user_signature, create = UserSignature.objects.get_or_create(user=user)
        if signature_image: 
            user_signature.signature_image = signature_image  
            user_signature.save()
            logger.info(f"Updated signature for user {user.email}")
        elif create:
            user_signature.signature_image = signature_image
            user_signature.save()
            logger.info(f"Created new signature record for user {user.email}")

        if file:
            try:
                clean_file = clean_base64_string(file)
                
                pdf_data = base64.b64decode(clean_file)
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                file_name = f"other_document_{timestamp}.pdf"
                pdf_file = ContentFile(pdf_data, name=file_name)

                save_document = OtherDocument.objects.create(
                    user=request.user,
                    document_name=file_name,
                    file=pdf_file
                )
                logger.info(f"Successfully saved other document: {file_name}")
                
            except Exception as e:
                logger.error(f"Failed to decode and save file: {str(e)}")


        # Add the 3 items back to body_data
        if signature_image is not None:
            body_data['signatureImage'] = signature_image
        if document is not None:
            body_data['document'] = document
        if file is not None:
            if 'evidenceData' not in body_data or not isinstance(body_data['evidenceData'], dict):
                body_data['evidenceData'] = {}
            body_data['evidenceData']['file'] = file


        # create template value fields -- > to generate pdf form
        pdf_data = body_data.pop('pdf_data', None)
        generate_form = create_template_value_fields(pdf_data, notation)
        pdf_result, status = generate_pdf(generate_form, user, previous_claim)


        if status != 200:
            logger.error(f"PDF generation failed: {pdf_result}")


        # Prepare response
        response_data = {
            "notation": notation,
            "pdfs": pdf_result["pdfs"]
        }

        log = ActivityLog.objects.create(
                user=request.user,
                action=f"Generated VA form for user {request.user.email}",
                action_type='form_submission'
            )
        log.save()
        logger.info("Successfully processed request")

        # Send email notification to user
        va_form = pdf_result.get("va_form", None)
        if va_form:
            send_va_form_status_email_to_user(va_form.user.email, status, va_form)
        

        return HttpResponse(json.dumps(response_data), content_type='application/json', status=200)

    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON data: {str(e)}")
        return HttpResponse(json.dumps({"error": "Invalid JSON data"}), content_type='application/json', status=400)
    except Exception as e:
        logger.error(f"Server error: {str(e)}")
        return HttpResponse(json.dumps({"error": f"Server error: {str(e)}"}), content_type='application/json', status=500)
    







@api_view(['POST', 'GET', 'DELETE'])
def evidence_view(request):
    if request.method == 'GET':
        evidences = OtherDocument.objects.filter(user=request.user)
        serializer = OtherDocumentSerializer(evidences, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    
    elif request.method == 'DELETE':
        evidence_id = request.query_params.get('evidence_id')
        try:
            evidence = OtherDocument.objects.get(id=evidence_id, user=request.user)
            evidence.delete()
            return Response({"message": "Evidence deleted successfully"}, status=status.HTTP_200_OK)
        except OtherDocument.DoesNotExist:
            return Response({"error": "Evidence not found"}, status=404)

    elif request.method == 'POST':
        try:
            has_evidence = request.data.get('hasEvidence', 'no')
            files = request.FILES.getlist('file')
            evidence_type = request.data.get('evidenceType', '')
            if not has_evidence and not files and not evidence_type:
                return Response({"error": "Evidence data is missing"}, status=400)
            
            if has_evidence.lower() == 'no' or files == []:
                return Response({"message": "No evidence to save"}, status=status.HTTP_200_OK)

            if not files:
                return Response({"error": "No files provided"}, status=400)
            data = []
            for file in files:
                obj_ = OtherDocument.objects.create(document_type=evidence_type, file=file, user = request.user)
                data.append({
                    "id": obj_.id,
                    "document_name": obj_.document_name,
                    "document_type": obj_.document_type,
                    "file": obj_.file.url,
                })
            return Response({"message": "Evidence data saved successfully", "data": data}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"error": str(e)}, status=500)




    
    
@api_view(["POST"])
def genarate_narration(request):
    if request.method != 'POST':
        return HttpResponse("Invalid request method", status=400)

    try:
        bodYdata = json.loads(request.body)
        summery = generate_notation(bodYdata) 
        return Response({"notation": summery}, status=status.HTTP_200_OK)
    except json.JSONDecodeError:
        return HttpResponse(json.dumps({"error": "Invalid JSON data"}), content_type='application/json', status=400)
    

IFAX_API_URL = os.getenv("IFAX_API_URL", "https://api.ifaxapp.com/v1/customer/fax-send")
IFAX_API_KEY = os.getenv("IFAX_API_KEY", "79FEDE23-8D1F41C3-B0FD-8C682B51E7C4")  


import base64
import requests
import fitz  # PyMuPDF
from rest_framework.decorators import api_view
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from .models import VaForm, Document


def flatten_pdf(input_path, output_path):
    doc = fitz.open(input_path)
    for page in doc:
        page.clean_contents()
        page.wrap_contents()
        widgets = page.widgets()
        if widgets:
            for widget in widgets:
                widget.flatten()  # Flatten form field
    doc.save(output_path)



@api_view(["POST"])
def send_fax(request):
    try:
        fax_number = request.data.get("faxNumber")
        va_form_id = request.data.get("va_form_id")

        va_form = get_object_or_404(VaForm, id=va_form_id)
        documents = Document.objects.filter(va_form=va_form, document_type='va').first()

        if not documents:
            return Response({"error": "No document found"}, status=404)

        input_path = documents.file.path
        flattened_path = input_path.replace(".pdf", "_flattened.pdf")

        # Flatten the PDF
        flatten_pdf(input_path, flattened_path)

        # Read PDF as base64 (if API requires)
        with open(flattened_path, "rb") as f:
            fax_data = base64.b64encode(f.read()).decode("utf-8")

        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "accessToken": IFAX_API_KEY
        }

        payload = {
            "faxNumber": fax_number,
            "faxData": fax_data
        }

        response = requests.post(IFAX_API_URL, json=payload, headers=headers)
        response.raise_for_status()

        return Response({"response": response.json(), "message": "Fax sent successfully"}, status=response.status_code)

    except requests.exceptions.RequestException as e:
        return Response({"error": str(e)}, status=500)
    except Exception as e:
        return Response({"error": str(e)}, status=500)

    
    

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def generated_va_form_list(request):
    """
    List all VA forms submitted by the authenticated user.
    """
    try:
        va_forms = VaForm.objects.filter(user=request.user)
        serializer = VaFormSerializer(va_forms, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    except Exception as e:
        logger.error(f"Error fetching VA forms: {str(e)}")
        return Response({"error": "Failed to fetch VA forms"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)



@api_view(['GET'])
@permission_classes([IsAuthenticated])
def va_form_pdf_list(request, form_id):
    """
    List all PDFs associated with a specific VA form.
    """
    try:
        va_form = get_object_or_404(VaForm, id=form_id, user=request.user)
        documents = Document.objects.filter(va_form=va_form, document_type='va')
        serializer = DocumentSerializer(documents, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)
    except Exception as e:
        logger.error(f"Error fetching VA form PDFs: {str(e)}")
        return Response({"error": "Failed to fetch VA form PDFs"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def debug_pdf_fields(request):
    """Debug endpoint to check PDF field positions"""
    try:
        from .utils import debug_pdf_field_positions
        
        # You can specify a particular PDF and field name
        pdf_name = request.GET.get('pdf', 'VBA-21-526EZ-ARE.pdf')
        field_name = request.GET.get('field', None)
        
        pdf_path = os.path.join(settings.STATICFILES_DIRS[0], 'pdfs', pdf_name)
        
        if not os.path.exists(pdf_path):
            return Response({
                'error': f'PDF not found: {pdf_name}',
                'path': pdf_path
            }, status=404)
        
        # Run debug
        debug_pdf_field_positions(pdf_path, field_name)
        
        return Response({
            'message': 'Debug completed - check server logs',
            'pdf': pdf_name,
            'field': field_name,
            'pdf_path': pdf_path
        })
        
    except Exception as e:
        logger.error(f"Debug error: {str(e)}")
        return Response({'error': str(e)}, status=500)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def test_signature_placement(request):
    """Test endpoint to debug signature placement"""
    try:
        data = request.data
        pdf_name = data.get('pdf_name', 'VBA-21-526EZ-ARE.pdf')
        field_name = data.get('field_name', 'veteranservice_member_signature_required')
        base64_image = data.get('signature_image')
        
        if not base64_image:
            return Response({
                'error': 'signature_image (base64) is required'
            }, status=400)
        
        # Find PDF
        pdf_dir = os.path.join(settings.STATICFILES_DIRS[0], 'pdfs') if hasattr(settings, 'STATICFILES_DIRS') and settings.STATICFILES_DIRS else os.path.join(settings.BASE_DIR, 'static', 'pdfs')
        input_pdf = os.path.join(pdf_dir, pdf_name)
        
        if not os.path.exists(input_pdf):
            return Response({
                'error': f'PDF not found: {pdf_name}',
                'searched_path': input_pdf
            }, status=404)
        
        # Create test output
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_filename = f'test_signature_{timestamp}_{pdf_name}'
        output_pdf = os.path.join(settings.MEDIA_ROOT, output_filename)
        
        # Read PDF and test field detection
        reader = PdfReader(input_pdf)
        fields = reader.get_fields()
        
        # Debug field information
        field_info = {}
        if field_name in fields:
            field_obj = fields[field_name]
            field_info = {
                'found': True,
                'type': field_obj.get('/FT', 'Unknown'),
                'raw_rect': str(field_obj.get('/Rect', 'Not found'))
            }
        else:
            field_info = {
                'found': False,
                'available_fields': list(fields.keys())[:20]  # Show first 20 fields
            }
        
        # Test position detection
        from .utils import get_field_position_and_page
        position = get_field_position_and_page(reader, field_name)
        
        # Test signature placement
        signature_success = False
        if position:
            from .utils import add_signature_to_pdf_with_pymupdf
            import shutil
            
            # Copy input to temp file
            temp_pdf = os.path.join(settings.MEDIA_ROOT, f'temp_{output_filename}')
            shutil.copy2(input_pdf, temp_pdf)
            
            signature_fields = {field_name: base64_image}
            # Suppress MuPDF errors during signature processing
            with SuppressMuPDFErrors():
                signature_success = add_signature_to_pdf_with_pymupdf(temp_pdf, output_pdf, signature_fields, reader)
            
            # Clean up temp file
            if os.path.exists(temp_pdf):
                os.remove(temp_pdf)
        
        result = {
            'pdf_name': pdf_name,
            'field_name': field_name,
            'field_info': field_info,
            'detected_position': position,
            'signature_placement_success': signature_success,
            'output_file': output_filename if signature_success else None,
            'output_path': f'/media/{output_filename}' if signature_success else None
        }
        
        return Response(result, status=200)
        
    except Exception as e:
        logger.error(f"Test signature placement error: {str(e)}")
        import traceback
        return Response({
            'error': str(e),
            'traceback': traceback.format_exc()
        }, status=500)
    


import requests   
from datetime import datetime
from django.core.mail import EmailMultiAlternatives

@api_view(['POST'])
@permission_classes([])
def get_in_touch_today(request):
    try:
        first_name = request.data.get('first_name')
        last_name = request.data.get('last_name')
        email = request.data.get('email')
        phone = request.data.get('phone')
        message = request.data.get('message')

        

        if not first_name or not email or not message:
            return Response({"error": "All fields are required."}, status=400)
        # Send email to site admin (not to the user)
        admin_email = 'support@valrpro.com'
        msg = EmailMultiAlternatives(
            subject=f'New Contact Form Submission from {first_name} {last_name}',
            body=f"""
            First Name: {first_name}
            Last Name: {last_name}
            Email: {email}
            Phone: {phone}

            Message: {message}
            """,
            from_email="hijabpoint374@gmail.com",
            to=[admin_email]
        )
        msg.send()
        return Response({"message": "Thank you for getting in touch!"}, status=200)

    except Exception as e:
        logger.error(f"Error in get_in_touch_today: {str(e)}")
        return Response({"error": "An error occurred while processing your request."}, status=500)
    


# webhook payload {'jobId': 12345, 'faxCallLength': 59, 'faxCallStart': 1699574434, 'faxCallEnd': 1699574493, 'faxTotalPages': 1, 'success': True, 'fromNumber': '+19073131400', 'toNumber': '+19073131400', 'code': 0, 'message': 'NORMAL_CLEARING', 'faxReceivedPages': 1, 'faxStatus': 'received', 'direction': 'inbound', 'transactionId': 123123}
@csrf_exempt
@api_view(['POST'])
def fax_webhook(request):
    try:
        payload = json.loads(request.body)
        logger.info(f"Received fax webhook: {payload}")
        print("fax webhook payload", payload)

        job_id = payload.get('jobId')
        success = payload.get('success', False)
        if not job_id:
            logger.error("fax_webhook: Missing jobId in payload")
            return HttpResponse(status=400)
        if success:
            va_form = VaForm.objects.filter(fax_job_id=job_id).first()
            if va_form:
                va_form.fax_status = 'received'
                va_form.save()

                # utility function to send email notification to user
                send_fax_received_email_to_admins(va_form.user.email, va_form) 
            else:
                logger.warning(f"No VaForm found with fax_job_id {job_id}")
                
        return HttpResponse(status=200)
    except Exception as e:
        logger.error(f"Error processing fax webhook: {str(e)}")
        return HttpResponse(status=500)