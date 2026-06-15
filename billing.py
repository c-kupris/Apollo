# billing.py
import stripe
from functools import wraps
from flask import request, jsonify
from flask_login import current_user

stripe.api_key = STRIPE_SECRET_KEY

FEATURE_COSTS = {
    "capture": 500,
    "generate_pdf": 500,
    "save_pdf": 200,
    "unredact": 300,
    "group_share": 200,
}

def require_balance(feature):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            acct = stripe.Account.retrieve(current_user.stripe_account_id)
            balance = stripe.Balance.retrieve(stripe_account=acct.id)
            available = sum(b.amount for b in balance.available)
            cost = FEATURE_COSTS[feature]

            if available < cost:
                return jsonify({
                    "error": "insufficient_funds",
                    "required": cost,
                    "available": available
                }), 402

            return fn(*args, **kwargs)
        return wrapper
    return decorator


def charge_usage(feature):
    customer = User.get_or_create_customer(current_user)
    amount = FEATURE_COSTS[feature]

    item = stripe.InvoiceItem.create(
        customer=customer,
        amount=amount,
        currency="usd",
        description=f"{feature.replace('_',' ').title()} usage"
    )

    stripe.Invoice.create(
        customer=customer,
        auto_advance=True
    )

    UsageLog.create(
        user_id=current_user.id,
        feature=feature,
        amount=amount,
        invoice_item_id=item.id
    )


@app.post("/api/checkout")
@paid_required
def checkout():
    session = stripe.checkout.Session.create(
        mode="payment",
        customer=User.get_or_create_customer(current_user),
        payment_method_types=["card"],
        line_items=[{
            "price_data": {
                "currency": "usd",
                "product_data": {"name": "Apollo AI Credits"},
                "unit_amount": 1500
            },
            "quantity": 1
        }],
        success_url="https://www.apolloai.systems/payment_success",
        cancel_url="https://www.apolloai.systems/payment_failed"
    )
    return {"url": session.url}


@app.get("/api/wallet")
@paid_required
def wallet():
    acct = stripe.Account.retrieve(current_user.stripe_account_id)
    balance = stripe.Balance.retrieve(stripe_account=acct.id)

    available = sum(b.amount for b in balance.available)
    pending = sum(b.amount for b in balance.pending)

    return {
        "available": available,
        "pending": pending
    }


@app.post("/api/pdf/generate")
@paid_required
@require_balance("generate_pdf")
def generate_pdf():
    charge_usage("generate_pdf")
    return {"status": "ok"}


@app.post("/api/pdf/save")
@paid_required
@require_balance("save_pdf")
def save_pdf():
    charge_usage("save_pdf")
    return {"status": "ok"}


@app.post("/api/pdf/unredact")
@paid_required
@require_balance("unredact")
def unredact():
    charge_usage("unredact")
    return {"status": "ok"}


@app.post("/api/pdf/share")
@paid_required
@require_balance("group_share")
def share():
    charge_usage("group_share")
    return {"status": "ok"}
