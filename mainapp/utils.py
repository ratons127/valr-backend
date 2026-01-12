import json
import os
import io
import logging
import sys

import requests
from PyPDF2 import PdfReader
from django.shortcuts import get_object_or_404
import fitz  
from PIL import Image
import base64
from django.core.cache import cache
logger = logging.getLogger(__name__)


class SuppressMuPDFErrors:
    """Context manager to suppress MuPDF error messages."""
    def __enter__(self):
        self.original_stderr = sys.stderr
        self.original_stdout = sys.stdout
        sys.stderr = open(os.devnull, 'w')
        sys.stdout = open(os.devnull, 'w')
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        sys.stderr.close()
        sys.stdout.close()
        sys.stderr = self.original_stderr
        sys.stdout = self.original_stdout



def decode_base64_image(base64_string):
    try:
        if ',' in base64_string:
            base64_string = base64_string.split(',')[1]
        image_data = base64.b64decode(base64_string)
        image = Image.open(io.BytesIO(image_data))
        return image
    except Exception as e:
        logger.error(f"Error decoding base64 image: {str(e)}")
    
        return None




def list_pdf_fields(pdf_path):
    try:
        pdf_path = os.path.abspath(pdf_path)
        if not os.path.exists(pdf_path):
            logger.error(f"The file '{pdf_path}' does not exist.")
            return
        reader = PdfReader(pdf_path)
        fields = reader.get_fields()
        if not fields:
            logger.info("No fillable form fields found in the PDF.")
            return
        logger.info("PDF Form Fields (All Attributes)")
        logger.info(f"Total Fields: {len(fields)}")
        for field_name, field_info in fields.items():
            field_name = field_info.get("/T", "No Name")
            field_type = field_info.get("/FT", "No Type")
            field_value = field_info.get("/V", "No Value")
            logger.info(f"Field Name: {field_name}")
            logger.info(f"Field Type: {field_type}")
            logger.info(f"Raw Value: {field_value}")
    except Exception as e:
        logger.error(f"An error occurred: {str(e)}")









def get_field_position_and_page(reader, field_name):
    try:
        for page_num, page in enumerate(reader.pages):
            if '/Annots' in page:
                annotations = page['/Annots']
                if annotations:
                    for annot_ref in annotations:
                        try:
                            annot = annot_ref.get_object()
                            if annot and '/T' in annot:
                                annot_name = str(annot['/T']).strip()
                                annot_name = annot_name.replace('(', '').replace(')', '')
                                if annot_name == field_name and '/Rect' in annot:
                                    rect = annot['/Rect']
                                    result = {
                                        'page': page_num,
                                        'x': float(rect[0]),
                                        'y': float(rect[1]), 
                                        'width': float(rect[2] - rect[0]),
                                        'height': float(rect[3] - rect[1])
                                    }
                                    return result
                        except Exception:
                            continue
        fields = reader.get_fields()
        if field_name in fields:
            field_obj = fields[field_name]
            if '/Rect' in field_obj:
                rect = field_obj['/Rect']
                page_num = 0
                try:
                    if '/P' in field_obj:
                        page_ref = field_obj['/P']
                        for i, page in enumerate(reader.pages):
                            if page == page_ref.get_object():
                                page_num = i
                                break
                    if page_num == 0:
                        for i, page in enumerate(reader.pages):
                            if '/Annots' in page:
                                annotations = page.get('/Annots', [])
                                for annot_ref in annotations:
                                    try:
                                        annot = annot_ref.get_object()
                                        if '/T' in annot:
                                            annot_name = str(annot['/T']).replace('(', '').replace(')', '')
                                            if field_name in annot_name or annot_name in field_name:
                                                page_num = i
                                                break
                                    except:
                                        continue
                            if page_num != 0:
                                break
                except Exception:
                    pass
                result = {
                    'page': page_num,
                    'x': float(rect[0]),
                    'y': float(rect[1]),
                    'width': float(rect[2] - rect[0]),
                    'height': float(rect[3] - rect[1])
                }
                return result
        for page_num, page in enumerate(reader.pages):
            try:
                page_obj = page.get_object()
                page_content = str(page_obj)
                if field_name in page_content:
                    result = {
                        'page': page_num,
                        'x': 100,
                        'y': 100,
                        'width': 150,
                        'height': 50
                    }
                    return result
            except Exception:
                continue
        return None
    except Exception as e:
        logger.error(f"Error getting field position for {field_name}: {str(e)}")
        return None







def add_signature_to_pdf_with_pymupdf(input_pdf_path, output_pdf_path, signature_fields, reader):
    try:
        from PyPDF2 import PdfReader as PyPDF2Reader, PdfWriter as PyPDF2Writer
        from PyPDF2.generic import NameObject, BooleanObject
        base_reader = PyPDF2Reader(input_pdf_path)
        base_writer = PyPDF2Writer()
        for page in base_reader.pages:
            base_writer.add_page(page)
        if '/AcroForm' in base_reader.trailer['/Root']:
            acro_form = base_reader.trailer['/Root']['/AcroForm']
            base_writer._root_object.update({
                NameObject('/AcroForm'): base_writer._add_object(acro_form)
            })
            base_writer._root_object['/AcroForm'].update({
                NameObject('/NeedAppearances'): BooleanObject(True)
            })
        base_pdf_path = output_pdf_path + "_base.pdf"
        with open(base_pdf_path, 'wb') as f:
            base_writer.write(f)
        
        # Suppress MuPDF errors during signature processing
        with SuppressMuPDFErrors():
            try:
                doc = fitz.open(base_pdf_path)
                signature_success_count = 0
                for field_name, base64_string in signature_fields.items():
                    try:
                        field_info = get_field_position_and_page(reader, field_name)
                        if not field_info:
                            field_obj = reader.get_fields().get(field_name)
                            if field_obj and '/Rect' in field_obj:
                                rect = field_obj['/Rect']
                                field_info = {
                                    'page': 0,
                                    'x': float(rect[0]),
                                    'y': float(rect[1]),
                                    'width': float(rect[2] - rect[0]),
                                    'height': float(rect[3] - rect[1])
                                }
                            else:
                                continue
                        image = decode_base64_image(base64_string)
                        if not image:
                            continue
                        page_num = field_info['page']
                        if page_num >= doc.page_count:
                            page_num = 0
                        page = doc[page_num]
                        page_height = page.rect.height
                        pymupdf_x = field_info['x']
                        pymupdf_y = page_height - field_info['y'] - field_info['height']
                        rect = fitz.Rect(
                            pymupdf_x, 
                            pymupdf_y, 
                            pymupdf_x + field_info['width'], 
                            pymupdf_y + field_info['height']
                        )
                        img_byte_arr = io.BytesIO()
                        if image.mode in ('RGBA', 'LA'):
                            background = Image.new('RGB', image.size, (255, 255, 255))
                            background.paste(image, mask=image.split()[-1] if image.mode == 'RGBA' else None)
                            image = background
                        image.save(img_byte_arr, format='PNG')
                        try:
                            page.insert_image(rect, stream=img_byte_arr.getvalue(), keep_proportion=True)
                            signature_success_count += 1
                        except:
                            try:
                                pix = fitz.Pixmap(img_byte_arr.getvalue())
                                page.insert_image(rect, pixmap=pix, keep_proportion=True)
                                signature_success_count += 1
                            except:
                                continue
                    except Exception:
                        continue
                doc.save(output_pdf_path)
                doc.close()
            except Exception:
                import shutil
                shutil.copy2(base_pdf_path, output_pdf_path)
        
        try:
            if os.path.exists(base_pdf_path):
                os.remove(base_pdf_path)
        except:
            pass
        return True
    except Exception as e:
        logger.error(f"Critical error in signature placement: {str(e)}")
        import traceback
        logger.error(f"Full traceback: {traceback.format_exc()}")
        return False







def debug_pdf_field_positions(pdf_path, target_field_name=None):
    try:
        reader = PdfReader(pdf_path)
        doc = fitz.open(pdf_path)
        fields = reader.get_fields()
        if not fields:
            return
        for field_name, field_obj in fields.items():
            if target_field_name and target_field_name not in field_name:
                continue
            field_type = field_obj.get('/FT', 'Unknown')
            field_position = get_field_position_and_page(reader, field_name)
            if '/Rect' in field_obj:
                rect = field_obj['/Rect']
        doc.close()
    except Exception as e:
        logger.error(f"Error during PDF field position debug: {str(e)}")
        import traceback
        logger.error(f"Full traceback: {traceback.format_exc()}")




import io
from PyPDF2 import PdfReader, PdfWriter
from reportlab.pdfgen import canvas
from django.core.files.base import ContentFile
from mainapp.models import Document, EmailServiceConfig, VaForm  # change this to your actual model

def flatten_and_save_pdf(obj_id):
    """
    Convert a fillable PDF to normal PDF and save it to object's 'normal_file' field.
    """
    # Get the database object
    obj = Document.objects.get(id=obj_id)
    fillable_pdf_path= obj.file.path

    # Read the fillable PDF
    reader = PdfReader(fillable_pdf_path)
    writer = PdfWriter()

    # Extract form fields
    fields = reader.get_fields() or {}

    for page in reader.pages:
        packet = io.BytesIO()
        can = canvas.Canvas(packet, pagesize=page.mediabox[2:])  # keep same size

        # Draw form values on top of the page
        for key, value in fields.items():
            if value.get('/V'):
                rect = value.get('/Rect')
                if rect:
                    x, y = rect[0], rect[1]
                    can.drawString(x + 2, y + 2, str(value['/V']))

        can.save()
        packet.seek(0)
        overlay = PdfReader(packet)
        page.merge_page(overlay.pages[0])
        writer.add_page(page)

    # Save the flattened PDF to memory
    flattened_bytes = io.BytesIO()
    writer.write(flattened_bytes)
    flattened_bytes.seek(0)

    # Save to model's FileField
    file_name = "flattened.pdf"
    obj.normal_file.save(file_name, ContentFile(flattened_bytes.read()), save=True)

    print(f"✅ Flattened PDF saved to object ID {obj_id} (field: normal_file)")







IFAX_API_URL = "https://api.ifaxapp.com/v1/customer/fax-send"
ACCESS_TOKEN = "0DB514AB-29494A54-863D-790655F8C8BA"
CALLER_ID = os.getenv("CALLER_ID", "+1 (702) 552-1649")
FAX_NUMBER = os.getenv("FAX_NUMBER", "+1(403)406-2088")

def send_fax_multiple(va_form_id):
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "accessToken": ACCESS_TOKEN
    }

    payload = {
        "faxNumber": FAX_NUMBER,
        "callerId": CALLER_ID,
        "subject": "Test Fax",
        "from_name": "Sender Name",
        "to_name": "Receiver Name",
        "message": "This is a test fax",
        "faxQuality": "Standard",
        "faxData": []
    }

    va_form = VaForm.objects.get(id=va_form_id)
    docs = Document.objects.filter(va_form=va_form)

    for doc in docs:
        if doc.file:
            doc_url = doc.file.url

            payload["faxData"].append({
                "fileName": os.path.basename(doc.normal_file.name),
                "fileUrl": f"https://backend.valrpro.com{doc_url}"
            })

    response = requests.post(
        IFAX_API_URL,
        headers=headers,
        data=json.dumps(payload)
    )
    response_json = response.json()
    job_id = response_json.get("data", None).get("jobId", None)
    
    
    if response.status_code != 200:
        logger.error(f"Fax sending failed: {response_json}")
        return {"status": 400, "message": "Failed to send fax"}
    return {"status": 200, "job_id": job_id, "message": "Fax sent successfully"}





import threading
from django.core.mail import send_mail
from django.conf import settings

def send_fax_received_email_to_admins(va_form):
    config = cache.get('email_service_config')
    if not config:
        config = EmailServiceConfig.objects.first()
        cache.set('email_service_config', config)
        
    admin_emails = config.get_admin_emails()

    if not config or not config.user_send_email and not config.admin_send_email:
        return
    
    subject = "VA Form Fax Received"
    message = f"The fax for VA Form ID {va_form.id} submitted by {admin_emails} has been received."
    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[admin_emails],
        fail_silently=False,
    )




def send_va_form_status_email_to_user(email, status, va_form):
    config = cache.get('email_service_config')
    if not config:
        config = EmailServiceConfig.objects.first()
        cache.set('email_service_config', config)

    if not config or not config.user_send_email:
        return

    if status == 'pending':
        subject = "Your VA Form Received and is Pending"
        message = f"Your fax for VA Form ID {va_form.id} has been received."
    elif status == 'approved':
        subject = "Your VA Form Approved"
        message = f"Your fax for VA Form ID {va_form.id} has been approved."
    elif status == 'rejected':
        subject = "Your VA Form Rejected"
        message = f"Your fax for VA Form ID {va_form.id} has been rejected."

    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[email],
        fail_silently=False,
    )