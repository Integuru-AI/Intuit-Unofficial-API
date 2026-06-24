import os

from curl_cffi import requests


def run(headers, user_input):
    """List all connected bank accounts/cards with their IDs, names, and balances.

    No input required. Returns all bank accounts connected to the QBO company,
    including account IDs needed for other banking integrations.
    """
    try:
        data = _call_api(headers)
    except AuthError as e:
        return {"status_code": 401, "body": {"error": str(e)}}
    except InputError as e:
        return {"status_code": 400, "body": {"error": str(e)}}
    except Exception as e:
        return {"status_code": 500, "body": {"error": str(e)}}

    # Extract accounts from response
    accounts = []
    raw_accounts = data.get("accounts", [])
    for acc in raw_accounts:
        accounts.append({
            "id": acc.get("qboAccountId"),
            "name": acc.get("olbAccountNickname") or acc.get("qboAccountFullName"),
            "balance": acc.get("qboBalance"),
            "bank_balance": acc.get("bankBalance"),
            "type": acc.get("qboAccountType"),
            "account_number": acc.get("olbAccountNumber"),
            "institution_name": acc.get("fiName"),
            "last_updated": acc.get("lastUpdateTime"),
            "last_update_state": acc.get("lastUpdateState"),
        })

    return {
        "status_code": 200,
        "body": {
            "accounts": accounts,
            "total_count": len(accounts),
        },
    }


# === PRIVATE ===


class AuthError(Exception):
    pass


class InputError(Exception):
    pass


def _extract_company_id(cookie):
    """Extract company ID from cookies."""
    for part in cookie.split(";"):
        part = part.strip()
        if part.startswith("qbo.currentcompanyid="):
            return part.split("=", 1)[1]
    return None


def _build_headers(headers, company_id, cookie):
    """Build request headers for the OLB API."""
    api_key = os.environ.get("INTUIT_API_KEY", "YOUR_INTUIT_API_KEY")

    req_headers = {
        "accept": "*/*",
        "authorization": f"Intuit_APIKey intuit_apikey={api_key}, intuit_apikey_version=1.0",
        "content-type": "application/json; charset=UTF-8",
        "cookie": cookie,
        "referer": f"{BASE_URL}/app/banking",
        "intuit-company-id": company_id,
        "intuit-plugin-id": "integrations-datain-ui",
        "apikey": api_key,
        "authtype": "browser_auth",
    }

    # Add CSRF token and user ID if present in cookies
    for part in cookie.split(";"):
        part = part.strip()
        if part.startswith("qbo.csrftoken="):
            req_headers["csrftoken"] = part.split("=", 1)[1]
        elif part.startswith("qbn.authid="):
            req_headers["intuit-user-id"] = part.split("=", 1)[1]

    if "X-Csrf-Token" in headers:
        req_headers["x-csrf-token"] = headers["X-Csrf-Token"]

    return req_headers


def _call_api(headers):
    """Fetch initial banking data including all connected accounts."""
    cookie = headers.get("Cookie", "")
    company_id = _extract_company_id(cookie)

    if not company_id:
        raise InputError("Could not extract company ID from cookies")

    req_headers = _build_headers(headers, company_id, cookie)
    url = f"{BASE_URL}/api/neo/v1/company/{company_id}/olb/ng/getInitialData"

    response = requests.get(
        url,
        headers=req_headers,
        impersonate="chrome131",
        timeout=30,
    )

    if response.status_code == 302 or "accounts.intuit.com" in response.url:
        raise AuthError("Session expired")

    if response.status_code != 200:
        raise Exception(response.text)

    try:
        return response.json()
    except Exception as e:
        if "<html" in response.text.lower():
            raise AuthError("Session expired - received login page")
        raise Exception(f"Failed to parse response: {str(e)}")
