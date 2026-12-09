"""Example source for the billing rates methods.

Each bird:snippet region is harvested for the docs site + README; the keys
match the surface catalog (billing_rates.<leaf>). Hand-written and type-checked
(pyright includes examples/); nothing regenerates over it.
"""

from bird import Bird

client = Bird()


def billing_rates_sms_outbound() -> None:
    for rate in client.billing_rates.sms_outbound(country_code="US"):
        print(rate)


def billing_rates_sms_inbound() -> None:
    for rate in client.billing_rates.sms_inbound(country_code="US"):
        print(rate)


def billing_rates_sms_senders() -> None:
    for rate in client.billing_rates.sms_senders(country_code="US"):
        print(rate)


def billing_rates_sms_10dlc() -> None:
    for rate in client.billing_rates.sms_10dlc():
        print(rate)


def billing_rates_mms_outbound() -> None:
    for rate in client.billing_rates.mms_outbound(country_code="US"):
        print(rate)


def billing_rates_mms_inbound() -> None:
    for rate in client.billing_rates.mms_inbound(country_code="US"):
        print(rate)


def billing_rates_whatsapp_outbound() -> None:
    for rate in client.billing_rates.whatsapp_outbound(country_code="US"):
        print(rate)


def billing_rates_whatsapp_calling_outbound() -> None:
    for rate in client.billing_rates.whatsapp_calling_outbound(country_code="US"):
        print(rate)


def billing_rates_whatsapp_calling_inbound() -> None:
    for rate in client.billing_rates.whatsapp_calling_inbound():
        print(rate)


def billing_rates_voice_outbound() -> None:
    for rate in client.billing_rates.voice_outbound(country_code="US"):
        print(rate)


def billing_rates_voice_inbound() -> None:
    for rate in client.billing_rates.voice_inbound(country_code="US"):
        print(rate)


def billing_rates_voice_features() -> None:
    for rate in client.billing_rates.voice_features():
        print(rate)


def billing_rates_numbers() -> None:
    for rate in client.billing_rates.numbers(country_code="US"):
        print(rate)


def billing_rates_email() -> None:
    for rate in client.billing_rates.email():
        print(rate)


def billing_rates_amb() -> None:
    for rate in client.billing_rates.amb():
        print(rate)


def billing_rates_lookup_phone_number() -> None:
    for rate in client.billing_rates.lookup_phone_number():
        print(rate)


def billing_rates_lookup_email() -> None:
    for rate in client.billing_rates.lookup_email():
        print(rate)


def billing_rates_operator_networks() -> None:
    networks = client.billing_rates.operator_networks()
    print(networks.data)
