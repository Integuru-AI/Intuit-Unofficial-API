from curl_cffi import requests


# BASE_URL is injected at runtime by the platform
try:
    BASE_URL
except NameError:
    BASE_URL = "https://qbo.intuit.com"


def run(headers, user_input):
    """
    Fetches company information from QuickBooks Online.

    Returns company profile data including:
    - Company name
    - Company email
    - Company phone
    - Company website
    - Fiscal year start month
    """
    base_url = BASE_URL

    # Extract company ID from cookies
    cookie = headers.get("Cookie", "")
    import re
    match = re.search(r'qbo\.currentcompanyid=(\d+)', cookie)
    if not match:
        return {'status_code': 400, 'body': {'error': 'Company ID not found in cookies'}}

    company_id = match.group(1)

    # GraphQL endpoint for company settings
    url = "https://settingsfacade.api.intuit.com/graphql"

    # GraphQL query for company info
    query = '''query GetCompanyInfo_qbo_settings_facade{qbAppFoundationQbSettings(with:"CompanyInfo"){identity{company{profile{companyName companyEmail companyPhone companyWebsite fiscalYearStartMonth}}}}}'''

    # Request headers - use the settings facade API key
    request_headers = {
        "Cookie": headers.get("Cookie", ""),
        "Accept": "*/*",
        "Content-Type": "application/json",
        "authorization": "Intuit_APIKey intuit_apikey=prdakyresTdOMEHOWBxmIXnSzsXIEvTdmGt2vKFi,intuit_apikey_version=1.0",
        "intuit-company-id": company_id,
        "origin": "https://qbo.intuit.com",
        "referer": "https://qbo.intuit.com/",
    }

    payload = {"query": query}

    try:
        response = requests.post(
            url,
            json=payload,
            headers=request_headers,
            impersonate="chrome131",
            timeout=30
        )
    except Exception as e:
        return {'status_code': 500, 'body': {'error': f'Request failed: {str(e)}'}}

    # Check for session expiry - QBO returns 403 or redirects when session is invalid
    if response.status_code == 403:
        return {'status_code': 401, 'body': {'error': 'Session expired'}}

    if response.status_code == 302 or response.status_code == 301:
        # Check if redirecting to login page
        location = response.headers.get("Location", "")
        if "sign-in" in location or "login" in location:
            return {'status_code': 401, 'body': {'error': 'Session expired'}}

    if response.status_code != 200:
        return {'status_code': response.status_code, 'body': {'error': f'API request failed: {response.text}'}}

    try:
        result = response.json()
    except Exception as e:
        # Check if response is HTML login page
        if "<html" in response.text.lower() and ("sign-in" in response.text.lower() or "login" in response.text.lower()):
            return {'status_code': 401, 'body': {'error': 'Session expired'}}
        return {'status_code': 500, 'body': {'error': f'Failed to parse response: {str(e)}'}}

    # Check for GraphQL errors
    if "errors" in result and result["errors"]:
        error_msg = result["errors"][0].get("message", "Unknown GraphQL error")
        return {'status_code': 400, 'body': {'error': error_msg}}

    # Extract company info from response
    try:
        company_data = result["data"]["qbAppFoundationQbSettings"]["identity"]["company"]["profile"]

        company_info = {
            "company_id": company_id,
            "company_name": company_data.get("companyName"),
            "company_email": company_data.get("companyEmail"),
            "company_phone": company_data.get("companyPhone"),
            "company_website": company_data.get("companyWebsite"),
            "fiscal_year_start_month": company_data.get("fiscalYearStartMonth"),
        }

        return {'status_code': 200, 'body': company_info}
    except (KeyError, TypeError) as e:
        return {'status_code': 500, 'body': {'error': f'Failed to extract company info: {str(e)}'}}
