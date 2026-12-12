import uuid
import json
import time
import httpx

BASE = "http://127.0.0.1:8005/api"

def rnd_email():
    return f"test+{uuid.uuid4().hex[:8]}@example.com"

def safe_json(r):
    try:
        return r.json()
    except Exception:
        try:
            return r.text
        except Exception:
            return None


def redact_sensitive_fields(value):
    sensitive_fields = {
        "access_token",
        "authorization",
        "client_secret",
        "email",
        "password",
        "refresh_token",
    }
    if isinstance(value, dict):
        return {
            key: (
                "[REDACTED]"
                if key.lower() in sensitive_fields
                else redact_sensitive_fields(item)
            )
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [redact_sensitive_fields(item) for item in value]
    return value


def run():
    client = httpx.Client(timeout=20)
    results = []

    # 1. Register
    email = rnd_email()
    payload = {"name": "Test User", "email": email, "password": "Password123"}
    r = client.post(f"{BASE}/auth/register", json=payload)
    results.append(("POST /auth/register", r.status_code, safe_json(r)))
    if r.status_code >= 400:
        print("Register failed, aborting. Response:", r.status_code, r.text)
        dump(results)
        return
    token = r.json().get("access_token")
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Get current user
    r = client.get(f"{BASE}/auth/me", headers=headers)
    results.append(("GET /auth/me", r.status_code, safe_json(r)))
    user = safe_json(r) if r.status_code < 400 else None
    user_id = user.get("id")

    # 3. Create two accounts
    r = client.post(f"{BASE}/accounts", json={"user_id": user_id, "currency": "USD"})
    results.append(("POST /accounts (acc1)", r.status_code, safe_json(r)))
    acc1 = safe_json(r) if r.status_code < 400 else None
    acc1_id = acc1.get("id")

    r = client.post(f"{BASE}/accounts", json={"user_id": user_id, "currency": "USD"})
    results.append(("POST /accounts (acc2)", r.status_code, safe_json(r)))
    acc2 = safe_json(r) if r.status_code < 400 else None
    acc2_id = acc2.get("id")

    # 4. Deposit into acc1
    idem = str(uuid.uuid4())
    headers_idem = {"Idempotency-Key": idem}
    payload = {"account_id": acc1_id, "amount": "100.00", "currency": "USD", "reference_reason": "initial deposit"}
    r = client.post(f"{BASE}/transactions/deposit", json=payload, headers=headers_idem)
    results.append(("POST /transactions/deposit", r.status_code, safe_json(r)))
    deposit_tx = safe_json(r) if r.status_code < 400 else None
    deposit_tx_id = deposit_tx.get("transaction_id") if deposit_tx else None

    # 5. Get account transactions
    r = client.get(f"{BASE}/transactions/account/{acc1_id}")
    results.append((f"GET /transactions/account/{acc1_id}", r.status_code, safe_json(r)))

    # 6. Create a hold on acc1
    idem = str(uuid.uuid4())
    headers_h = {"idempotency-key": idem}
    payload = {"account_id": acc1_id, "amount": "10.00", "currency": "USD", "reference_reason": "hold test"}
    r = client.post(f"{BASE}/holds", json=payload, headers=headers_h)
    results.append(("POST /holds", r.status_code, safe_json(r)))
    hold = safe_json(r) if r.status_code < 400 else None
    hold_id = hold.get("hold_id") if hold else None

    # 7. Capture the hold
    if hold_id:
        r = client.post(f"{BASE}/holds/{hold_id}/capture")
        results.append((f"POST /holds/{hold_id}/capture", r.status_code, safe_json(r)))
        capture_tx = safe_json(r) if r.status_code < 400 else None
    else:
        results.append(("POST /holds/{hold_id}/capture", "skipped", None))

    # 8. Transfer from acc1 to acc2
    idem = str(uuid.uuid4())
    ref = str(uuid.uuid4())[:36]
    payload = {
        "sender_account_id": acc1_id,
        "receiver_account_id": acc2_id,
        "idempotency_key": idem,
        "reference": ref,
        "reference_reason": "transfer test",
        "currency": "USD",
        "amount": "20.00",
    }
    headers_id = {"Idempotency-Key": idem}
    r = client.post(f"{BASE}/transactions/transfer", json=payload, headers=headers_id)
    results.append(("POST /transactions/transfer", r.status_code, safe_json(r)))
    transfer_tx = safe_json(r) if r.status_code < 400 else None

    # 9. Get transaction by id (use deposit_tx_id if present)
    if deposit_tx_id:
        r = client.get(f"{BASE}/transactions/{deposit_tx_id}")
        results.append((f"GET /transactions/{deposit_tx_id}", r.status_code, safe_json(r)))

    # 10. Health
    r = client.get(f"{BASE}/health")
    results.append(("GET /health", r.status_code, safe_json(r)))

    # 11. User dashboard
    r = client.get(f"{BASE}/users/{user_id}/dashboard")
    results.append((f"GET /users/{user_id}/dashboard", r.status_code, safe_json(r)))

    # 12. Get user
    r = client.get(f"{BASE}/users/{user_id}")
    results.append((f"GET /users/{user_id}", r.status_code, safe_json(r)))

    dump(results)

def dump(results):
    out = {"results": []}
    for name, status, body in results:
        out["results"].append(
            {
                "endpoint": name,
                "status": status,
                "body": redact_sensitive_fields(body),
            }
        )
    with open("api_test_results.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, default=str)
    print("Saved results to api_test_results.json")

if __name__ == "__main__":
    run()
