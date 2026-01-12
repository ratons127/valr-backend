import requests

def send_fax(api_key, recipient_name, recipient_fax, files, subject="", message=""):
    """
    Send a fax with multiple PDF files using iFax API.

    Parameters:
    - api_key: Your iFax API Key
    - recipient_name: Name of the fax recipient
    - recipient_fax: Fax number of the recipient (with country code)
    - files: List of dicts with 'url' and 'filename'
        Example: [{"url": "https://example.com/file1.pdf", "filename": "file1.pdf"}, ...]
    - subject: Subject of the fax (optional)
    - message: Cover message (optional)

    Returns:
    - dict: API response JSON
    """

    base_url = "https://api.ifaxapp.com/v1/fax/send"

    headers = {
        "Content-Type": "application/json",
        "x-api-key": api_key
    }

    payload = {
        "recipient": {
            "name": recipient_name,
            "faxNumber": recipient_fax
        },
        "files": files,
        "coverPage": {
            "subject": subject,
            "message": message
        }
    }

    try:
        response = requests.post(base_url, json=payload, headers=headers)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        return {"error": str(e)}
