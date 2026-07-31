import stripe
from django.conf import settings


stripe.api_key = settings.STRIPE_SECRET_KEY


def create_stripe_product(course):
    """Создает продукт Stripe для курса."""
    product = stripe.Product.create(
        name=course.title,
        description=course.description or "",
    )
    return product


def create_stripe_price(amount, product_id):
    """Создает цену Stripe для продукта."""
    price = stripe.Price.create(
        currency="rub",
        unit_amount=int(amount * 100),
        product=product_id,
    )
    return price


def create_stripe_session(price_id):
    """Создает Checkout Session для оплаты."""
    session = stripe.checkout.Session.create(
        mode="payment",
        line_items=[
            {
                "price": price_id,
                "quantity": 1,
            }
        ],
        success_url="http://127.0.0.1:8000/payment/success/",
        cancel_url="http://127.0.0.1:8000/payment/cancel/",
    )
    return session


def retrieve_stripe_session(session_id):
    """Получает данные Checkout Session по ID."""
    session = stripe.checkout.Session.retrieve(session_id)
    return session
