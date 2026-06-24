import os

from curl_cffi import requests


def run(headers, user_input):
    """Get paginated bank transactions for a specific account.

    Requires an account_id (use list_bank_accounts to get available IDs).
    Supports pagination via offset/limit and filtering by review state.
    """
    # Validate required input
    account_id = user_input.get("account_id")
    if not account_id:
        return {"status_code": 400, "body": {"error": "account_id is required. Use the list_bank_accounts integration to get available account IDs."}}

    # Optional pagination parameters
    offset = user_input.get("offset", 0)
    limit = user_input.get("limit", 50)
    if limit > 50:
        limit = 50  # API max is 50

    # Optional filter parameters
    review_state = user_input.get("review_state", "PENDING")
    sort = user_input.get("sort", "description")
    ignore_matching = user_input.get("ignore_matching", False)
    txn_filter = user_input.get("txn_filter")

    try:
        data = _call_api(headers, account_id, offset, limit, review_state, sort, ignore_matching, txn_filter)
    except AuthError as e:
        return {"status_code": 401, "body": {"error": str(e)}}
    except InputError as e:
        return {"status_code": 400, "body": {"error": str(e)}}
    except Exception as e:
        return {"status_code": 500, "body": {"error": str(e)}}

    # Extract transactions from response
    raw_items = data.get("items", [])
    total_count = data.get("totalTransactionsCount")

    # Map transaction fields to a cleaner format
    transactions = []
    for item in raw_items:
        transactions.append({
            "id": item.get("id"),
            "date": item.get("olbTxnDate"),
            "amount": item.get("amount"),
            "description": item.get("description") or item.get("origDescription"),
            "original_description": item.get("origDescription"),
            "memo": item.get("fiMemo"),
            "account_id": item.get("qboAccountId"),
            "accept_type": item.get("acceptType"),
            "is_credit_card_payment": item.get("creditCardPayment"),
            "is_transfer": item.get("transfer"),
            "suggestion_confidence": item.get("suggestionConfidence"),
            "category_source": item.get("categorySource"),
            "payee_source": item.get("payeeSource"),
        })

    has_more = False
    if total_count is not None:
        has_more = (offset + len(transactions)) < total_count

    return {
        "status_code": 200,
        "body": {
            "transactions": transactions,
            "count": len(transactions),
            "offset": offset,
            "limit": limit,
            "total_count": total_count,
            "has_more": has_more,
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


def _build_headers(headers, company_id, cookie, offset, limit):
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
        "x-range": f"items={offset}-{offset + limit - 1}",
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


def _call_api(headers, account_id, offset, limit, review_state, sort, ignore_matching, txn_filter):
    """Fetch bank transactions for a specific account with pagination."""
    cookie = headers.get("Cookie", "")
    company_id = _extract_company_id(cookie)

    if not company_id:
        raise InputError("Could not extract company ID from cookies")

    req_headers = _build_headers(headers, company_id, cookie, offset, limit)
    url = f"{BASE_URL}/api/neo/v1/company/{company_id}/olb/ng/getTransactions"

    params = {
        "accountId": account_id,
        "sort": sort,
        "reviewState": review_state,
        "ignoreMatching": str(ignore_matching).lower(),
    }
    if txn_filter:
        params["txnFilter"] = txn_filter

    response = requests.get(
        url,
        params=params,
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
