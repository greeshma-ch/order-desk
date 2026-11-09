"""backend/tests/golden/test_owner_parser_golden.py

Golden test suite for Owner Commands parser.
Covers SPEC section 16 seed cases plus >= 30 expanded cases.
"""

import pytest
from backend.app.engine.owner_parser import parse_owner_command


class TestOwnerParserGolden:
    """SPEC section 16 seed cases."""

    def test_seed_hinglish_ready_and_dispatch(self):
        # "order tayyar hai, customer ko bolo delivery boy 20 mins mein delivery kar dega"
        # -> READY_AND_DISPATCH, eta 20 (order implicit if exactly one active)
        active = [{"id": 10, "customer_name": "Rina", "items": [{"name": "Cake"}]}]
        cmd = parse_owner_command(
            "order tayyar hai, customer ko bolo delivery boy 20 mins mein delivery kar dega",
            active_orders=active,
        )
        assert cmd.intent == "READY_AND_DISPATCH"
        assert cmd.eta_minutes == 20
        assert cmd.order_id == 10
        assert not cmd.ambiguous

    def test_seed_hinglish_accept_time(self):
        # "Rina ka cake kal paanch baje tak ho jayega"
        # -> ACCEPT, ready_at tomorrow 17:00
        active = [{"id": 11, "customer_name": "Rina", "items": [{"name": "Cake"}]}]
        cmd = parse_owner_command(
            "Rina ka cake kal paanch baje tak ho jayega",
            active_orders=active,
        )
        assert cmd.intent == "ACCEPT"
        assert cmd.order_id == 11
        assert cmd.ready_at is not None
        assert cmd.ready_at.hour == 17

    def test_seed_hinglish_unavailable(self):
        # "chocolate khatam hai order 12 mein"
        # -> UNAVAILABLE(order 12, chocolate)
        active = [{"id": 12, "customer_name": "Rina", "items": [{"name": "Chocolate Cake"}]}]
        cmd = parse_owner_command(
            "chocolate khatam hai order 12 mein",
            active_orders=active,
        )
        assert cmd.intent == "UNAVAILABLE"
        assert cmd.order_id == 12
        assert "chocolate" in cmd.item.lower()

    def test_seed_hinglish_ready_pickup(self):
        # "order 12 ready hai, pickup ke liye bol do"
        # -> READY(order 12, pickup)
        active = [{"id": 12, "customer_name": "Rina", "items": []}]
        cmd = parse_owner_command(
            "order 12 ready hai, pickup ke liye bol do",
            active_orders=active,
        )
        assert cmd.intent == "READY"
        assert cmd.order_id == 12
        assert cmd.mode == "pickup"

    def test_seed_hinglish_delay(self):
        # "das minute late hoga"
        # -> DELAY 10 (ask which order if several active)
        active = [
            {"id": 10, "customer_name": "A", "items": []},
            {"id": 11, "customer_name": "B", "items": []},
        ]
        cmd = parse_owner_command(
            "das minute late hoga",
            active_orders=active,
        )
        assert cmd.intent == "DELAY"
        assert cmd.minutes == 10
        assert cmd.ambiguous is True
        assert cmd.candidate_order_ids == [10, 11]

    def test_seed_hinglish_list_pending(self):
        # "kitne order pending hain" -> LIST pending
        cmd = parse_owner_command("kitne order pending hain")
        assert cmd.intent == "LIST"
        assert cmd.filter == "pending"

    def test_seed_hi_ready_and_dispatch(self):
        # "ऑर्डर तैयार है, कस्टमर को बोलो डिलीवरी बॉय बीस मिनट में पहुँच जाएगा" -> READY_AND_DISPATCH, eta 20
        active = [{"id": 5, "customer_name": "Ramesh", "items": []}]
        cmd = parse_owner_command(
            "ऑर्डर तैयार है, कस्टमर को बोलो डिलीवरी बॉय बीस मिनट में पहुँच जाएगा",
            active_orders=active,
        )
        assert cmd.intent == "READY_AND_DISPATCH"
        assert cmd.eta_minutes == 20
        assert cmd.order_id == 5

    def test_seed_bn_ready_and_dispatch(self):
        # "অর্ডার রেডি, কাস্টমারকে বলো ডেলিভারি বয় বিশ মিনিটে পৌঁছে যাবে" -> READY_AND_DISPATCH, eta 20
        active = [{"id": 6, "customer_name": "Suman", "items": []}]
        cmd = parse_owner_command(
            "অর্ডার রেডি, কাস্টমারকে বলো ডেলিভারি বয় বিশ মিনিটে পৌঁছে যাবে",
            active_orders=active,
        )
        assert cmd.intent == "READY_AND_DISPATCH"
        assert cmd.eta_minutes == 20
        assert cmd.order_id == 6

    def test_seed_benglish_ready_and_dispatch(self):
        # "order ready, customer ke bolo delivery boy kuri minute e pouche jabe" -> READY_AND_DISPATCH, eta 20
        active = [{"id": 7, "customer_name": "Joy", "items": []}]
        cmd = parse_owner_command(
            "order ready, customer ke bolo delivery boy kuri minute e pouche jabe",
            active_orders=active,
        )
        assert cmd.intent == "READY_AND_DISPATCH"
        assert cmd.eta_minutes == 20
        assert cmd.order_id == 7

    def test_seed_en_ready_and_dispatch(self):
        # "Order 12 is ready, tell the customer the delivery boy will deliver in 20 minutes"
        # -> READY_AND_DISPATCH(order 12, eta 20)
        cmd = parse_owner_command(
            "Order 12 is ready, tell the customer the delivery boy will deliver in 20 minutes"
        )
        assert cmd.intent == "READY_AND_DISPATCH"
        assert cmd.order_id == 12
        assert cmd.eta_minutes == 20


class TestOwnerParserExpanded:
    """Expanded test suite covering >= 30 diverse commands."""

    @pytest.mark.parametrize(
        "text,expected_intent,expected_decision",
        [
            ("yes", "CONFIRM_ACTION", True),
            ("ha bhej do", "CONFIRM_ACTION", True),
            ("haan", "CONFIRM_ACTION", True),
            ("theek hai send kar do", "CONFIRM_ACTION", True),
            ("ok", "CONFIRM_ACTION", True),
            ("sure bhej do", "CONFIRM_ACTION", True),
            ("no", "CONFIRM_ACTION", False),
            ("nahi mat bhejo", "CONFIRM_ACTION", False),
            ("ruk jao", "CONFIRM_ACTION", False),
            ("cancel", "CONFIRM_ACTION", False),
            ("don't send", "CONFIRM_ACTION", False),
        ],
    )
    def test_confirm_action(self, text, expected_intent, expected_decision):
        cmd = parse_owner_command(text)
        assert cmd.intent == expected_intent
        assert cmd.decision == expected_decision

    def test_accept_explicit_order_id(self):
        cmd = parse_owner_command("Order 15 accept kar lo, kal shaam 6 baje tak")
        assert cmd.intent == "ACCEPT"
        assert cmd.order_id == 15
        assert cmd.ready_at is not None
        assert cmd.ready_at.hour == 18

    def test_accept_english(self):
        cmd = parse_owner_command("Confirm order 22, ready tomorrow at 11 am")
        assert cmd.intent == "ACCEPT"
        assert cmd.order_id == 22
        assert cmd.ready_at is not None
        assert cmd.ready_at.hour == 11

    def test_reject_explicit_order(self):
        cmd = parse_owner_command("Order 14 cancel kar do")
        assert cmd.intent == "REJECT"
        assert cmd.order_id == 14

    def test_reject_english(self):
        cmd = parse_owner_command("Reject order 9")
        assert cmd.intent == "REJECT"
        assert cmd.order_id == 9

    def test_reject_by_customer_name(self):
        active = [{"id": 3, "customer_name": "Pooja", "items": []}]
        cmd = parse_owner_command("Pooja ka order nahi ho payega", active_orders=active)
        assert cmd.intent == "REJECT"
        assert cmd.order_id == 3

    def test_unavailable_vanilla(self):
        cmd = parse_owner_command("Order 4 mein vanilla khatam hai")
        assert cmd.intent == "UNAVAILABLE"
        assert cmd.order_id == 4
        assert "vanilla" in cmd.item.lower()

    def test_unavailable_paneer(self):
        cmd = parse_owner_command("Paneer is unavailable for order 8")
        assert cmd.intent == "UNAVAILABLE"
        assert cmd.order_id == 8
        assert "paneer" in cmd.item.lower()

    def test_ready_pickup_english(self):
        cmd = parse_owner_command("Order 7 is ready for pickup")
        assert cmd.intent == "READY"
        assert cmd.order_id == 7
        assert cmd.mode == "pickup"

    def test_ready_implicit_single(self):
        active = [{"id": 42, "customer_name": "Amit", "items": []}]
        cmd = parse_owner_command("Order ready hai", active_orders=active)
        assert cmd.intent == "READY"
        assert cmd.order_id == 42
        assert not cmd.ambiguous

    def test_ready_ambiguous_two_active(self):
        active = [
            {"id": 10, "customer_name": "A", "items": []},
            {"id": 20, "customer_name": "B", "items": []},
        ]
        cmd = parse_owner_command("Ready hai", active_orders=active)
        assert cmd.intent == "READY"
        assert cmd.ambiguous is True
        assert cmd.candidate_order_ids == [10, 20]

    def test_out_for_delivery_explicit(self):
        cmd = parse_owner_command("Order 18 dispatch ho gaya, 15 minute mein deliver hoga")
        assert cmd.intent == "OUT_FOR_DELIVERY"
        assert cmd.order_id == 18
        assert cmd.eta_minutes == 15

    def test_out_for_delivery_english(self):
        cmd = parse_owner_command("Order 5 is out for delivery, will reach in 25 mins")
        assert cmd.intent == "OUT_FOR_DELIVERY"
        assert cmd.order_id == 5
        assert cmd.eta_minutes == 25

    def test_delay_explicit_order(self):
        cmd = parse_owner_command("Order 12 late hoga 15 mins")
        assert cmd.intent == "DELAY"
        assert cmd.order_id == 12
        assert cmd.minutes == 15

    def test_delay_english(self):
        cmd = parse_owner_command("Delay order 30 by 20 minutes")
        assert cmd.intent == "DELAY"
        assert cmd.order_id == 30
        assert cmd.minutes == 20

    def test_delay_implicit_single(self):
        active = [{"id": 101, "customer_name": "Sunita", "items": []}]
        cmd = parse_owner_command("Aadha ghanta deri hobe", active_orders=active)
        assert cmd.intent == "DELAY"
        assert cmd.order_id == 101
        assert not cmd.ambiguous

    def test_relay_hinglish(self):
        cmd = parse_owner_command(
            "Order 12 ke customer ko bolo hum extra tissue pack kar rahe hain"
        )
        assert cmd.intent == "RELAY"
        assert cmd.order_id == 12
        assert "extra tissue" in cmd.text

    def test_relay_english(self):
        cmd = parse_owner_command("Tell customer order 6: chef is preparing fresh batch")
        assert cmd.intent == "RELAY"
        assert cmd.order_id == 6
        assert "fresh batch" in cmd.text

    def test_list_today(self):
        cmd = parse_owner_command("Today orders list dikhao")
        assert cmd.intent == "LIST"
        assert cmd.filter == "today"

    def test_summary_hinglish(self):
        cmd = parse_owner_command("Aaj ka summary batao")
        assert cmd.intent == "SUMMARY"

    def test_summary_english(self):
        cmd = parse_owner_command("Show today's summary")
        assert cmd.intent == "SUMMARY"

    def test_item_match_resolution(self):
        active = [
            {"id": 1, "customer_name": "A", "items": [{"name": "Vanilla Cake"}]},
            {"id": 2, "customer_name": "B", "items": [{"name": "Chocolate Cake"}]},
        ]
        cmd = parse_owner_command("Chocolate wala cake ready hai", active_orders=active)
        assert cmd.intent == "READY"
        assert cmd.order_id == 2
        assert not cmd.ambiguous

    def test_bengali_script_unavailable(self):
        cmd = parse_owner_command("অর্ডার 10 এ চকলেট শেষ")
        assert cmd.intent == "UNAVAILABLE"
        assert cmd.order_id == 10

    def test_hindi_script_accept(self):
        cmd = parse_owner_command("ऑर्डर 8 स्वीकार कर लो, कल शाम 5 बजे तक हो जाएगा")
        assert cmd.intent == "ACCEPT"
        assert cmd.order_id == 8
        assert cmd.ready_at is not None
        assert cmd.ready_at.hour == 17
