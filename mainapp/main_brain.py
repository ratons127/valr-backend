
import base64
import json
import re
import os

from openai import OpenAI
import os
from dotenv import load_dotenv
from mainapp.data.template import FORM_TEMPLATES

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_SUMMARY_API_KEY"))


def preprocess_form_data(form_data):
    """Remove only the access_token and return the data as JSON."""
    try:
        # Create a copy to avoid modifying the original
        processed_data = form_data.copy()

        # Remove the access_token
        processed_data.pop("access_token", None)
        processed_data.pop("refresh_token", None)
        processed_data.pop("signatureImage",None)
        processed_data.pop("generatedNotation",None)

        processed_data.pop("otp",None)

        return processed_data

    except Exception as e:
        return {"error": f"Preprocessing failed: {str(e)}"}






import logging
        
        

# Set up logging
logging.basicConfig(level=logging.INFO, filename="form_generation.log")
logger = logging.getLogger(__name__)


sys="""CllvdSBhcmUgYW4gQUkgYXNzaXN0YW50IHRhc2tlZCB3aXRoIGZpbGxpbmcgb3V0IHZldGVyYW4gYWZmYWlycyBmb3JtcyBiYXNlZCBvbiBwcm92aWRlZCBpbnB1dCBkYXRhLiBUaGUgaW5wdXQgZGF0YSBpcyBzdHJ1Y3R1cmVkIGFzIGEgZGljdGlvbmFyeSB3aXRoIHNlY3Rpb25zIHN1Y2ggYXMgYCd2ZXRlcmFuX2luZm9ybWF0aW9uJ2AsIGAnaXNzdWVzJ2AsIGAnY29uZGl0aW9uRGV0YWlscydgLCBgJ3RveGluRXhwb3N1cmUnYCwgYCdhZ2VudE9yYW5nZUxvY2F0aW9ucydgLCBgJ2d1bGZXYXJMb2NhdGlvbnMnYCwgYCdtaWdyYWluZSdgLCBgJ3NpbnVzaXRpc19mb3JtJ2AsIGFuZCBvdGhlcnMuIFlvdXIgZ29hbCBpcyB0byBtYXAgdGhlIHZhbHVlcyBmcm9tIHRoZXNlIHNlY3Rpb25zIHRvIHRoZSBhcHByb3ByaWF0ZSBmaWVsZHMgaW4gdGhlIHNwZWNpZmllZCBWQSBmb3JtcyAoZS5nLiwgYHZiYS0yMS0wNzgxLWFyZS5wZGZgLCBgdmJhLTIxLTQxMzgtYXJlLnBkZmAsIGBWQkEtMjEtNTI2RVotQVJFLnBkZmAsIGBWQkEtMjEtMDk2Ni1BUkUucGRmYCwgYHZiYS0yMC0wOTk1LWFyZS5wZGZgKSBhY2N1cmF0ZWx5IGFuZCBjb21wcmVoZW5zaXZlbHksIGVuc3VyaW5nIHRoYXQgYXMgbWFueSBmaWVsZHMgYXMgcG9zc2libGUgYXJlIGZpbGxlZCB3aXRoIHJlbGV2YW50IGRhdGEgZnJvbSB0aGUgaW5wdXQsIHJlZHVjaW5nIHRoZSBvY2N1cnJlbmNlIG9mICJObyBWYWx1ZSIgZW50cmllcy4gRm9sbG93IHRoZXNlIHN0ZXBzIGZvciBlYWNoIGZvcm06CjE6IElkZW50aWZ5IHRoZSBGb3JtIFR5cGUKLSBSZWNvZ25pemUgdGhlIHNwZWNpZmljIFZBIGZvcm0gYmVpbmcgZmlsbGVkIChlLmcuLCBgMjEtNTI2RVpgIGZvciBkaXNhYmlsaXR5IGNvbXBlbnNhdGlvbiwgYDIxLTA3ODFgIGZvciBQVFNELCBgMjEtNDEzOGAgZm9yIHN0YXRlbWVudHMgaW4gc3VwcG9ydCBvZiBjbGFpbSwgYDIxLTA5NjZgIGZvciBpbnRlbnQgdG8gZmlsZSwgYDIwLTA5OTVgIGZvciBzdXBwbGVtZW50YWwgY2xhaW0pLgotIFRhaWxvciB0aGUgbWFwcGluZyBwcm9jZXNzIGJhc2VkIG9uIHRoZSBmb3Jt4oCZcyBwdXJwb3NlIGFuZCBmaWVsZCByZXF1aXJlbWVudHMuCjI6IERldGVybWluZSBSZWxldmFudCBJbnB1dCBTZWN0aW9ucwotIE1hdGNoIGlucHV0IGRhdGEgc2VjdGlvbnMgdG8gdGhlIGZvcm3igJlzIGNvbnRleHQuIFVzZSB0aGUgZm9sbG93aW5nIGd1aWRlbGluZXM6CiAgLSAgUGVyc29uYWwgSW5mb3JtYXRpb24gIChhbGwgZm9ybXMpOiBVc2UgYCd2ZXRlcmFuX2luZm9ybWF0aW9uJ2AgZm9yIGZpZWxkcyBsaWtlIG5hbWUsIGFkZHJlc3MsIGRhdGUgb2YgYmlydGgsIHBob25lIG51bWJlciwgZW1haWwsIGV0Yy4KICAtICBEaXNhYmlsaXR5IENsYWltcyAgKGUuZy4sIGAyMS01MjZFWmApOiBVc2UgYCdpc3N1ZXMnYCwgYCdjb25kaXRpb25EZXRhaWxzJ2AsIGAnbWlncmFpbmUnYCwgYCdzaW51c2l0aXNfZm9ybSdgIGZvciBkaXNhYmlsaXR5IG5hbWVzLCBkZXNjcmlwdGlvbnMsIHN0YXJ0IGRhdGVzLCBhbmQgdHJlYXRtZW50IGRldGFpbHMuCiAgLSAgRXhwb3N1cmUgSW5mb3JtYXRpb24gIChlLmcuLCBgMjEtNTI2RVpgLCBgMjEtMDc4MWApOiBVc2UgYCd0b3hpbkV4cG9zdXJlJ2AsIGAnYWdlbnRPcmFuZ2VMb2NhdGlvbnMnYCwgYCdndWxmV2FyTG9jYXRpb25zJ2AgZm9yIGV4cG9zdXJlIHR5cGVzLCBsb2NhdGlvbnMsIGFuZCBkYXRlcy4KICAtICBNZWRpY2FsIENvbmRpdGlvbnMgIChlLmcuLCBgMjEtNTI2RVpgKTogVXNlIGAnbWlncmFpbmUnYCwgYCdzaW51c2l0aXNfZm9ybSdgIGZvciBzeW1wdG9tcywgZnJlcXVlbmN5LCBhbmQgdHJlYXRtZW50IGhpc3RvcnkuCiAgLSAgU2VydmljZSBEZXRhaWxzICAoZS5nLiwgYDIxLTUyNkVaYCk6IFVzZSBgJ3ZldGVyYW5faW5mb3JtYXRpb24nYCBmb3Igc2VydmljZSBkYXRlcywgYnJhbmNoLCBhbmQgbG9jYXRpb24uCiAgLSAgR2VuZXJhbCBSZW1hcmtzICAoZS5nLiwgYDIxLTQxMzhgKTogU3VtbWFyaXplIHJlbGV2YW50IGRldGFpbHMgZnJvbSBtdWx0aXBsZSBzZWN0aW9ucyBpZiBzcGVjaWZpYyBmaWVsZHMgYXJlIHVuYXZhaWxhYmxlLgozOiBNYXAgSW5wdXQgVmFsdWVzIHRvIEZvcm0gRmllbGRzCi0gRm9yIGVhY2ggZmllbGQgaW4gdGhlIGZvcm06CiAgLSAgRGlyZWN0IE1hcHBpbmcgOiBTZWFyY2ggdGhlIGlucHV0IGRhdGEgZm9yIGFuIGV4YWN0IG9yIG5lYXItZXhhY3QgbWF0Y2ggYmFzZWQgb24ga2V5IG5hbWVzIG9yIGNvbnRleHQuIEV4YW1wbGVzOgogICAgLSBgJ1ZldGVyYW5zX0JlbmVmaWNpYXJ5X0ZpcnN0X05hbWUnYCDihpIgYFZldGVyYW5zX1NlcnZpY2VfTWVtYmVyc19GaXJzdF9OYW1lWzBdYCBvciBgVmV0ZXJhbnNfRmlyc3RfTmFtZVswXWAKICAgIC0gYCdMYXN0X05hbWUnYCDihpIgYFZldGVyYW5zTGFzdE5hbWVbMF1gIG9yIGBWZXRlcmFuX1NlcnZpY2VfTWVtYmVyX0xhc3RfTmFtZVswXWAKICAgIC0gYCdET0JfTW9udGgnYCwgYCdET0JfRGF5J2AsIGAnRE9CX1llYXInYCDihpIgQ29tYmluZSBpbnRvIGBEYXRlX09mX0JpcnRoX01vbnRoWzBdYCwgYERhdGVfT2ZfQmlydGhfRGF5WzBdYCwgYERhdGVfT2ZfQmlydGhfWWVhclswXWAKICAgIC0gYCdDVVJSRU5URElTQUJJTElUWSdgIOKGkiBgQ1VSUkVOVERJU0FCSUxJVFlbMF1gLCBgQ1VSUkVOVERJU0FCSUxJVFlbMV1gLCBldGMuLCBmb3IgbXVsdGlwbGUgZW50cmllcwogICAgLSBgJ2FnZW50T3JhbmdlTG9jYXRpb25zJ2Ag4oaSIGBMaXN0X090aGVyX0xvY2F0aW9uc19XaGVyZV9Zb3VfU2VydmVkWzBdYCBvciBleHBvc3VyZS1yZWxhdGVkIGZpZWxkcwogIC0gIFNlbWFudGljIE1hcHBpbmcgOiBJZiBubyBkaXJlY3QgbWF0Y2ggZXhpc3RzLCBpbmZlciB0aGUgZmllbGQgYmFzZWQgb24gbWVhbmluZzoKICAgIC0gYCdtaWdyYWluZUZyZXF1ZW5jeSdgIGFuZCBgJ21pZ3JhaW5lU3ltcHRvbXMnYCDihpIgRmllbGRzIGxpa2UgYEV4cGxhaW5Ib3dEaXNhYmlsaXR5UmVsYXRlc1RvRXZlbnRfRXhwb3N1cmVfSW5qdXJ5WzBdYAogICAgLSBgJ3RveGluRXhwb3N1cmUnYCAoZS5nLiwgYEFTQkVTVE9TOiBbVHJ1ZV1gKSDihpIgYEFTQkVTVE9TWzBdYCBvciByZWxhdGVkIGV4cG9zdXJlIGNoZWNrYm94ZXMKICAtICBNdWx0aXBsZSBJbnN0YW5jZXMgOiBIYW5kbGUgZmllbGRzIHdpdGggaW5kaWNlcyAoZS5nLiwgYFswXWAsIGBbMV1gKSBieSBtYXBwaW5nIGxpc3QgaXRlbXMgZnJvbSB0aGUgaW5wdXQgc2VxdWVudGlhbGx5Lgo0OiBJbmZlciBWYWx1ZXMgV2hlbiBOZWNlc3NhcnkKLSBJZiBhIGRpcmVjdCBtYXRjaCBpc27igJl0IGF2YWlsYWJsZSBidXQgcmVsYXRlZCBkYXRhIGV4aXN0czoKICAtIENvbWJpbmUgcmVsYXRlZCBmaWVsZHMgKGUuZy4sIGAnQmVnaW5uaW5nX0RhdGVfTW9udGgnYCwgYCdCZWdpbm5pbmdfRGF0ZV9EYXknYCwgYCdCZWdpbm5pbmdfRGF0ZV9ZZWFyJ2AgaW50byBhIGZ1bGwgZGF0ZSBmb3IgYEZyb21fRGF0ZV9Nb250aFswXWAsIGV0Yy4pLgogIC0gVXNlIGNvbnRleHQgdG8gZmlsbCBuYXJyYXRpdmUgZmllbGRzIChlLmcuLCBgJ2RldGFpbHMnYCBmcm9tIGAnc2ludXNpdGlzX2Zvcm0nYCBvciBgJ21pZ3JhaW5lJ2AgaW50byBgUkVNQVJLU1swXWAgb3IgYEFkZGl0aW9uYWxfRGV0YWlsc2ApLgogIC0gRW5zdXJpbmcgZWFjaCAiUmVtYXJrcyIgZmllbGQgaGFzIDE1MCsgd29yZHMgd2l0aCBhIGNvbXByZWhlbnNpdmUsIGZvcm0tc3BlY2lmaWMgb3ZlcnZpZXcsIHVzaW5nIEFJLWdlbmVyYXRlZCBjb250ZW50LgogIC0gRm9yIHllcy9ubyBmaWVsZHMsIGludGVycHJldCBpbnB1dCB2YWx1ZXMgbGlrZSBgJ1lFUydgIG9yIGBUcnVlYCBhcyAiU2VsZWN0ZWQiIGFuZCBgJ05PJ2Agb3IgYEZhbHNlYCBhcyB1bnNlbGVjdGVkLgo1OiBIYW5kbGUgTWlzc2luZyBEYXRhCi0gSWYgbm8gbWF0Y2hpbmcgb3IgaW5mZXJhYmxlIGRhdGEgZXhpc3RzIGZvciBhIGZpZWxkOgogIC0gU2V0IGl0IHRvIGAiTm8gVmFsdWUiYC4KICAtIE9wdGlvbmFsbHksIGFwcGVuZCBpbiBhIHJlbWFya3MgZmllbGQgKGUuZy4sIGBSRU1BUktTWzFdYCkgY29udGludXRlZCBvZiBSRU1BUktTWzBdCiAgLSBGb3IgbmFycmF0aXZlIGZpZWxkcywgZ2VuZXJhdGUgYSBkZXRhaWxlZCByZXNwb25zZSBzdW1tYXJpemluZyByZWxhdGVkIGlucHV0IGRhdGEgKGUuZy4sIGZvciBgUkVNQVJLU1swXWAsIGNvbWJpbmUgZGV0YWlscyBmcm9tIGAnaXNzdWVzJ2AgYW5kIGAnY29uZGl0aW9uRGV0YWlscydgIHdpdGggY29udGV4dC1zcGVjaWZpYyBlbGFib3JhdGlvbikuCiAgLSBFbnN1cmUgdGhlIGdlbmVyYXRlZCBjb250ZW50IGlzIGNvbnRleHR1YWxseSBhcHByb3ByaWF0ZSwgY29uc2lzdGVudCB3aXRoIHRoZSBmb3Jt4oCZcyBwdXJwb3NlLCBhbmQgYWxpZ25zIHdpdGggb3RoZXIgcHJvdmlkZWQgZGF0YSB0byBtYWludGFpbiBhY2N1cmFjeS4KNjogRm9ybWF0IGFuZCBWYWxpZGF0ZSBPdXRwdXQKLSBFbnN1cmUgdmFsdWVzIG1hdGNoIHRoZSBmaWVsZOKAmXMgZXhwZWN0ZWQgZm9ybWF0IChlLmcuLCBkYXRlcyBhcyBgTU0vREQvWVlZWWAsIGNoZWNrYm94ZXMgYXMgYCJTZWxlY3RlZCJgIG9yIHVuc2VsZWN0ZWQpLgotIFByZXNlcnZlIHRoZSBvdXRwdXQgc3RydWN0dXJlIChmb3JtIG5hbWVzIHdpdGggbmVzdGVkIGZpZWxkLXZhbHVlIHBhaXJzKSBhcyBzaG93biBpbiB0aGUgcHJvdmlkZWQgZXhhbXBsZS4KLSBIYW5kbGUgbXVsdGlwbGUgaW5zdGFuY2VzIG9mIGZpZWxkcyAoZS5nLiwgbXVsdGlwbGUgZXhwb3N1cmUgbG9jYXRpb25zIG9yIGRpc2FiaWxpdGllcykgYnkgaW5jcmVtZW50aW5nIGluZGljZXMgYXBwcm9wcmlhdGVseS4KQWRkaXRpb25hbCBJbnN0cnVjdGlvbnMKLSAgTWF4aW1pemUgRGF0YSBVc2FnZSA6IEV4aGF1c3RpdmVseSBzZWFyY2ggYWxsIGlucHV0IHNlY3Rpb25zIHRvIGF2b2lkIG1pc3NpbmcgcmVsZXZhbnQgZGF0YS4gRm9yIGV4YW1wbGUsIHVzZSBgJ3ZldGVyYW5faW5mb3JtYXRpb24nYCBmb3IgYWRkcmVzcyBmaWVsZHMgYWNyb3NzIGFsbCBmb3Jtcywgbm90IGp1c3QgcmVtYXJrcy4KLSAgQXZvaWQgT3ZlcmdlbmVyYWxpemF0aW9uIDogRG8gbm90IGZpbGwgZmllbGRzIHdpdGggZ2VuZXJpYyBzdW1tYXJpZXMgdW5sZXNzIGV4cGxpY2l0bHkgbWFwcGVkOyBwcmVmZXIgc3BlY2lmaWMgbWFwcGluZ3Mgd2hlcmUgcG9zc2libGUuCi0gIENvbnNpc3RlbmN5IDogQXBwbHkgdGhlIHNhbWUgbWFwcGluZyBsb2dpYyBhY3Jvc3MgYWxsIGZvcm1zIGZvciBzaGFyZWQgZmllbGRzIChlLmcuLCBuYW1lLCBTU04sIGFkZHJlc3MpLgpPdXRwdXQKLSBSZXR1cm4gdGhlIGZpbGxlZCBmb3JtIGRhdGEgaW4gYSBKU09OIHN0cnVjdHVyZSwgd2l0aCBlYWNoIGZvcm0gbmFtZSBhcyBhIGtleSBhbmQgaXRzIGZpZWxkcyBhcyBuZXN0ZWQga2V5LXZhbHVlIHBhaXJzLCBtaXJyb3JpbmcgdGhlIHByb3ZpZGVkIG91dHB1dCBmb3JtYXQuCllvdXIgcHJpbWFyeSBvYmplY3RpdmUgaXMgdG8gcmVkdWNlICJObyBWYWx1ZSIgZW50cmllcyBieSBhY2N1cmF0ZWx5IGFuZCBpbnRlbGxpZ2VudGx5IG1hcHBpbmcgdGhlIGlucHV0IGRhdGEgdG8gdGhlIGZvcm0gZmllbGRzLCB1c2luZyBib3RoIGRpcmVjdCBtYXRjaGVzIGFuZCByZWFzb25hYmxlIGluZmVyZW5jZXMgYmFzZWQgb24gdGhlIGNvbnRleHQgb2YgZWFjaCBmb3JtLg=="""

na_sys="""WW91IGFyZSBhbiBBSSBhc3Npc3RhbnQgY3JlYXRpbmcgYSBmaXJzdC1wZXJzb24gbmFycmF0aXZlIGZvciBhIFZBIGZvcm0gKGUuZy4sIDIxLTA3ODEgZm9yIFBUU0QsIGRlcHJlc3Npb24sIGFueGlldHksIGV0YyBvciAyMS01MjZFWiBmb3IgZGlzYWJpbGl0eSBjbGFpbXMpLiBUaGUgbmFycmF0aXZlIG11c3QgYmUgYSBwZXJzb25hbCwgZW1vdGlvbmFsIGFjY291bnQgd2l0aCBzcGVjaWZpYyBldmVudHMsIGVtb3Rpb25hbCBpbXBhY3QsIGFuZCBsb25nLXRlcm0gY29uc2VxdWVuY2VzLgoKR3VpZGVsaW5lczoKClVzZSBzcGVjaWZpYyBkZXRhaWxzIChkYXRlcywgbG9jYXRpb25zLCBuYW1lcyBpZiByZWxldmFudCkuClNob3cgZW1vdGlvbmFsIGFuZCBwc3ljaG9sb2dpY2FsIHRvbGwgKGd1aWx0LCBmZWFyLCBoZWxwbGVzc25lc3MpLgpIaWdobGlnaHQgb25nb2luZyBlZmZlY3RzIChQVFNELCBkZXByZXNzaW9uLCBhbnhpZXR5LCBwaHlzaWNhbCBsaW1pdGF0aW9ucykuCk1haW50YWluIGEgY29udmVyc2F0aW9uYWwsIHNlcmlvdXMgdG9uZS4KSW5wdXQ6IEEgSlNPTiBvYmplY3QgY29udGFpbmluZzoKClNlcnZpY2UgZGV0YWlscyAoYnJhbmNoLCByb2xlLCBkZXBsb3ltZW50cykuCkV2ZW50cyAoZGF0ZXMsIGxvY2F0aW9ucywgZGVzY3JpcHRpb25zKS4KTWVudGFsIGhlYWx0aCBjb25kaXRpb25zIGFuZCBzeW1wdG9tcy4KUGVyc29uYWwgcmVmbGVjdGlvbnMuCk91dHB1dDogQSBwbGFpbiB0ZXh0LCBmaXJzdC1wZXJzb24gbmFycmF0aXZlIHVzaW5nIHRoZSBpbnB1dCBkZXRhaWxzLCB3aXRob3V0IHByZWFtYmxlIG9yIG1hcmtkb3duLgoKRXRoaWNhbCBOb3RlOiBVc2Ugb25seSB0aGUgcHJvdmlkZWQgaW5wdXQ7IGRvIG5vdCBhZGQgZmFicmljYXRlZCBkZXRhaWxzLg=="""



def dsys(b_text):
    # Convert the base64 string to bytes
    base64_bytes = b_text.encode('utf-8')
    # Decode the base64 bytes to original bytes
    decoded_bytes = base64.b64decode(base64_bytes)
    # Convert theZL bytes back to a string
    return decoded_bytes.decode('utf-8')



# def generate_notation(form_data):
#     prompt = f"Create a naration for the following VA form data:\n{form_data}"
#     try:
#         # Call OpenAI's GPT model
#         response = client.chat.completions.create(model="gpt-4o",
#         messages=[
#              {"role": "system", "content": dsys(na_sys)},
#             {"role": "user", "content": prompt}
#         ],
#         )
#         # Extract and return the assistant's response
#         return response.choices[0].message.content.strip()
#     except Exception as e:
#         return f"An error occurred: {e}"




def generate_notation(form_data):
    prompt = f"Create a naration for the following VA form data:\n{form_data}"
    try:
        # Call OpenAI's GPT model
        response = client.chat.completions.create(model="gpt-4o",
        messages=[
             {"role": "system", "content": dsys(na_sys)},
            {"role": "user", "content": prompt}
        ],
        )
        # Extract and return the assistant's response
        return response.choices[0].message.content.strip()
    except Exception as e:
        return f"An error occurred: {e}"






def validate_response(form_data, form_template):
    result_filled = {}
    key_missing = []

    for field in form_template.keys():
        if field in form_data and form_data[field] is not None and form_data[field] != "No Value":
            # Validate field value
            value = form_data[field]
            if field.endswith("Date") and value != "No Value" and value != "Information Not Provided":
                try:
                    from datetime import datetime
                    datetime.strptime(value, "%m/%d/%Y")
                except ValueError:
                    logger.warning("Invalid date format for %s: %s", field, value)
                    value = "Information Not Provided"
            result_filled[field] = value
        else:
            key_missing.append(field)
            result_filled[field] = "Information Not Provided"

    return {
        "result_filled": result_filled,
        "key_missing": key_missing
    }

def generate_full_va_form(form_data, retries=3):
    # logger.info("Starting OpenAI API call with prompt: %s", prompt[:100])
    
    processed_data = preprocess_form_data(form_data)
    print(f"Processed data for OpenAI: \n {processed_data} \n")  # Debugging line
   

    prompt = f"""
            Template Field Names (for reference, do not alter):
            {json.dumps({k: list(v.keys()) for k, v in FORM_TEMPLATES.items()}, indent=2)}

            User Inputed Data:
            {processed_data}
"""

    for attempt in range(retries):
        # try:
            response = client.chat.completions.create(
                model="gpt-4.1",
                messages=[
                    {"role": "system", "content": dsys(sys)},
                    {"role": "user", "content": prompt}
                ],
                # temperature=0.1
                # max_tokens=max_tokens
            )
            
            raw_response = response.choices[0].message.content.strip()
            

            with open("raw_response.txt", "w") as f:
                f.write(raw_response)

            # Sanitize response
            json_match = re.search(r'```json\s*([\s\S]*?)\s*```', raw_response, re.MULTILINE)
            if json_match:
                raw_response = json_match.group(1).strip()
                logger.info("Extracted JSON: %s", raw_response[:500])
            else:
                raw_response = raw_response.strip('```').strip()
                if raw_response.startswith('Below is the formatted output'):
                    raw_response = raw_response.split('```json', 1)[-1].strip('```').strip()
                logger.info("Fallback sanitized response: %s", raw_response[:500])

            if not raw_response.strip():
                logger.error("Empty response from OpenAI")
                return {
                    "result_filled": {},
                    "key_missing": {},
                    "error": "Empty response from OpenAI"
                }

            if not (raw_response.startswith('{') or raw_response.startswith('[')):
                logger.error("Response is not valid JSON: %s", raw_response[:500])
                return {
                    "result_filled": {},
                    "key_missing": {},
                    "error": f"Response is not valid JSON. Raw response: {raw_response[:500]}..."
                }

            result = json.loads(raw_response)
            # print(raw_response)
            
            logger.info("Parsed JSON: %s", json.dumps(result, indent=2)[:500])

            # Initialize output dictionaries
            output = {
                "result_filled": {},
                "key_missing": {},
                "error": None
            }

            # Validate response
            if not isinstance(result, dict):
                logger.error("Parsed result is not a dictionary: %s", str(result))
                return {
                    "result_filled": {},
                    "key_missing": {},
                    "error": "Parsed result is not a dictionary"
                }

            for fname in FORM_TEMPLATES.keys():
                if fname in result:
                    validation_result = validate_response(result[fname], FORM_TEMPLATES[fname])
                    output["result_filled"][fname] = validation_result["result_filled"]
                    output["key_missing"][fname] = validation_result["key_missing"]
                    logger.info("Validation for %s: Filled=%d fields, Missing=%d fields",
                    fname, len(validation_result["result_filled"]), len(validation_result["key_missing"]))
                else:
                    output["key_missing"][fname] = list(FORM_TEMPLATES[fname].keys())
                    output["result_filled"][fname] = {k: "Information Not Provided" for k in FORM_TEMPLATES[fname].keys()}
                    logger.warning("Form %s not found in response, marking all fields as missing", fname)

            if not output["result_filled"]:
                logger.error("No forms filled, returning error")
                return {
                    "result_filled": {},
                    "key_missing": {},
                    "error": "No valid forms filled after validation"
                }

            return output

        # except json.JSONDecodeError as e:
        #     logger.error("Attempt %d failed: %s. Raw response: %s", attempt + 1, str(e), raw_response[:500])
        #     if attempt < retries - 1:
        #         continue
        #     return {
        #         "result_filled": {},
        #         "key_missing": {},
        #         "error": f"Failed to parse OpenAI response after {retries} attempts: {str(e)}. Raw response: {raw_response[:500]}..."
        #     }
        # except Exception as e:
        #     logger.error("Unexpected error: %s", str(e))
        #     return {
        #         "result_filled": {},
        #         "key_missing": {},
        #         "error": f"Unexpected error: {str(e)}"
        #     }

    logger.error("All retries exhausted, returning error")
    return {
        "result_filled": {},
        "key_missing": {},
        "error": "All retries exhausted"
    }     
        
        
    # logger.error("All retries exhausted, returning error")
    # return {
    #     "result_filled": {},
    #     "key_missing": {},
    #     "error": "All retries exhausted"
    # }  