"""Server-side identity providers. Credentials and provider payloads stay off the browser."""
import re
import requests


class VerificationError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def post(provider, url, **kwargs):
    try:
        response = requests.post(url, timeout=(3, 8), allow_redirects=False, **kwargs)
    except requests.RequestException:
        raise VerificationError(f"{provider} could not be reached. Please try again.", 503) from None
    if response.status_code == 429:
        raise VerificationError("Too many verification requests. Wait before trying again.", 429)
    if provider == "Twilio" and response.status_code == 404 and url.endswith("VerificationCheck"):
        raise VerificationError("The code expired or was already used. Request a new code.")
    if response.status_code in (400, 422):
        raise VerificationError(f"{provider} could not verify these details. Check them and try again.")
    if not 200 <= response.status_code < 300:
        raise VerificationError(f"{provider} verification is unavailable. Check the provider configuration.", 503)
    try:
        payload = response.json()
    except ValueError:
        payload = None
    if not isinstance(payload, dict):
        raise VerificationError(f"{provider} returned an unreadable result. Try again.", 502)
    return payload


def twilio_request(config, resource, form):
    account, token, service = (config[key] for key in (
        "TWILIO_ACCOUNT_SID","TWILIO_AUTH_TOKEN","TWILIO_VERIFY_SERVICE_SID"))
    if not (token and re.fullmatch(r"AC[0-9a-fA-F]{32}",account)
            and re.fullmatch(r"VA[0-9a-fA-F]{32}",service)):
        raise VerificationError("SMS login needs Twilio Verify credentials in the server .env file.", 503)
    return post("Twilio",f"https://verify.twilio.com/v2/Services/{service}/{resource}",
                auth=(account,token),data=form)


def send_code(config, phone):
    data = twilio_request(config, "Verifications", {"To":"+91"+phone,"Channel":"sms"})
    sid = data.get("sid")
    if data.get("status") != "pending" or not isinstance(sid,str) or not re.fullmatch(r"VE[0-9a-fA-F]{32}",sid):
        raise VerificationError("Twilio did not accept the SMS request. Try again.", 502)
    return sid


def check_code(config, sid, phone, code):
    if not sid or not re.fullmatch(r"VE[0-9a-fA-F]{32}",sid) or not re.fullmatch(r"[0-9]{4,10}",code):
        raise VerificationError("Enter the SMS code sent to your mobile number.")
    data = twilio_request(config, "VerificationCheck", {"VerificationSid":sid,"Code":code})
    if data.get("status") != "approved" or data.get("sid") != sid or data.get("to") != "+91"+phone:
        raise VerificationError("The code was not approved. Check your SMS or request a new code.")


def verify_pan(config, pan):
    key = config["BULKPE_API_KEY"]
    if not key:
        raise VerificationError("PAN verification needs a Bulkpe API key in the server .env file.",503)
    payload = post("Bulkpe","https://api.bulkpe.in/client/verifyPan",
                   headers={"Authorization":f"Bearer {key}"},json={"pan":pan})
    data = payload.get("data")
    if (payload.get("status") is not True or payload.get("statusCode") != 200
            or not isinstance(data,dict) or data.get("isPanValid") is not True
            or data.get("pan") != pan or data.get("statusCode",200) != 200):
        raise VerificationError("Bulkpe did not confirm this PAN. Check the number and try again.")
    return (data.get("name") or "").strip() if isinstance(data.get("name"),str) else ""

