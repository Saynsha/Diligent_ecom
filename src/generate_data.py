from __future__ import annotations

import csv
import json
import random
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Sequence

from faker import Faker


SEED = 20240115
NUM_CUSTOMERS = 10_000
NUM_SUPPLIERS = 50
NUM_PRODUCTS = 2_000
NUM_CATEGORIES = 40
NUM_ORDERS = 50_000
NUM_COUPONS = 200


class EcommerceDataGenerator:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = data_dir
        self.data_dir.mkdir(parents=True, exist_ok=True)

        random.seed(SEED)
        self.fake = Faker()
        Faker.seed(SEED)

        self.start_date = datetime(2023, 1, 1)
        self.end_date = datetime(2024, 12, 31, 23, 59, 59)

        # Storage
        self.customers: List[Dict] = []
        self.addresses: List[Dict] = []
        self.customer_addresses: Dict[int, List[int]] = defaultdict(list)
        self.suppliers: List[Dict] = []
        self.product_categories: List[Dict] = []
        self.products: List[Dict] = []
        self.product_category_map: List[Dict] = []
        self.inventory: List[Dict] = []
        self.coupons: List[Dict] = []
        self.orders: List[Dict] = []
        self.order_items: List[Dict] = []
        self.payments: List[Dict] = []
        self.refunds: List[Dict] = []
        self.shipments: List[Dict] = []
        self.shipment_tracking: List[Dict] = []
        self.order_coupons: List[Dict] = []
        self.cart_events: List[Dict] = []
        self.page_views: List[Dict] = []
        self.product_reviews: List[Dict] = []
        self.support_tickets: List[Dict] = []
        self.support_messages: List[Dict] = []

        # Helpers
        self.order_financials: Dict[int, Dict[str, float]] = defaultdict(
            lambda: {"subtotal": 0.0, "discount": 0.0, "tax": 0.0}
        )
        self.order_items_lookup: Dict[int, List[int]] = defaultdict(list)
        self.payments_by_order: Dict[int, List[int]] = defaultdict(list)
        self.shipments_by_order: Dict[int, List[int]] = defaultdict(list)
        self.summary_counts: Dict[str, int] = {}

    def run(self) -> None:
        self.generate_customers_and_addresses()
        self.generate_suppliers()
        self.generate_product_categories()
        self.generate_products()
        self.generate_product_category_map()
        self.generate_inventory()
        self.generate_coupons()
        self.generate_orders()
        self.generate_order_items()
        self.generate_order_coupons()
        self.finalize_orders()
        self.generate_payments()
        self.generate_shipments()
        self.generate_refunds()
        self.generate_cart_events_and_page_views()
        self.generate_product_reviews()
        self.generate_support_data()
        self.write_all()
        self.print_summary()

    # --------------------------------------------------------------------- #
    # Generators
    # --------------------------------------------------------------------- #
    def generate_customers_and_addresses(self) -> None:
        address_id = 1
        for customer_id in range(1, NUM_CUSTOMERS + 1):
            created_at = self.random_datetime()
            updated_at = created_at + timedelta(
                days=random.randint(0, 120), seconds=random.randint(0, 86_400)
            )
            customer_status = self.weighted_choice(
                [
                    ("active", 0.85),
                    ("inactive", 0.1),
                    ("banned", 0.05),
                ]
            )
            customer = {
                "customer_id": customer_id,
                "external_id": f"CUSTEXT-{customer_id:06d}",
                "first_name": self.fake.first_name(),
                "last_name": self.fake.last_name(),
                "email": self.fake.unique.email(),
                "phone": self.fake.phone_number(),
                "marketing_opt_in": int(random.random() < 0.4),
                "customer_status": customer_status,
                "created_at": created_at.isoformat(sep=" "),
                "updated_at": updated_at.isoformat(sep=" "),
            }
            self.customers.append(customer)

            num_addresses = random.randint(1, 3)
            for idx in range(num_addresses):
                address = {
                    "address_id": address_id,
                    "customer_id": customer_id,
                    "label": ["Home", "Office", "Other"][min(idx, 2)],
                    "recipient_name": f"{customer['first_name']} {customer['last_name']}",
                    "line1": self.fake.street_address(),
                    "line2": self.fake.secondary_address(),
                    "city": self.fake.city(),
                    "state": self.fake.state_abbr(),
                    "postal_code": self.fake.postcode(),
                    "country": "US",
                    "phone": customer["phone"],
                    "is_default": int(idx == 0),
                    "created_at": created_at.isoformat(sep=" "),
                }
                self.addresses.append(address)
                self.customer_addresses[customer_id].append(address_id)
                address_id += 1

    def generate_suppliers(self) -> None:
        for supplier_id in range(1, NUM_SUPPLIERS + 1):
            created_at = self.random_datetime()
            supplier = {
                "supplier_id": supplier_id,
                "name": f"{self.fake.company()} Supply",
                "contact_email": self.fake.company_email(),
                "contact_phone": self.fake.phone_number(),
                "address": self.fake.address().replace("\n", ", "),
                "supplier_status": self.weighted_choice(
                    [("active", 0.9), ("suspended", 0.1)]
                ),
                "created_at": created_at.isoformat(sep=" "),
            }
            self.suppliers.append(supplier)

    def generate_product_categories(self) -> None:
        roots = min(10, NUM_CATEGORIES // 2)
        for category_id in range(1, NUM_CATEGORIES + 1):
            if category_id <= roots:
                parent_id = None
            else:
                parent_id = random.randint(1, roots)
            created_at = self.random_datetime()
            slug = f"{self.fake.word()}-{category_id}"
            category = {
                "category_id": category_id,
                "parent_category_id": parent_id,
                "name": self.fake.sentence(nb_words=2).replace(".", ""),
                "slug": slug,
                "category_status": self.weighted_choice(
                    [("active", 0.92), ("inactive", 0.08)]
                ),
                "created_at": created_at.isoformat(sep=" "),
            }
            self.product_categories.append(category)

    def generate_products(self) -> None:
        for product_id in range(1, NUM_PRODUCTS + 1):
            supplier_id = random.randint(1, NUM_SUPPLIERS)
            created_at = self.random_datetime()
            product_status = self.weighted_choice(
                [("active", 0.85), ("draft", 0.05), ("discontinued", 0.1)]
            )
            base_price = round(random.uniform(5, 500), 2)
            product = {
                "product_id": product_id,
                "supplier_id": supplier_id,
                "sku": f"SKU-{product_id:06d}",
                "name": self.fake.catch_phrase(),
                "description": self.fake.paragraph(nb_sentences=2),
                "brand": self.fake.company(),
                "base_price": base_price,
                "currency": "USD",
                "weight_grams": round(random.uniform(100, 5_000), 2),
                "product_status": product_status,
                "created_at": created_at.isoformat(sep=" "),
                "updated_at": (created_at + timedelta(days=10)).isoformat(sep=" "),
            }
            self.products.append(product)

    def generate_product_category_map(self) -> None:
        for product in self.products:
            categories = random.sample(
                range(1, NUM_CATEGORIES + 1), random.randint(1, 3)
            )
            for idx, category_id in enumerate(categories):
                self.product_category_map.append(
                    {
                        "product_id": product["product_id"],
                        "category_id": category_id,
                        "primary_flag": int(idx == 0),
                    }
                )

    def generate_inventory(self) -> None:
        location_codes = ["WH1", "WH2", "WH3", "STORE1", "STORE2", "STORE3"]
        inventory_id = 1
        for product in self.products:
            for location_code in random.sample(
                location_codes, random.randint(1, len(location_codes))
            )[:2]:
                qty_on_hand = random.randint(0, 500)
                quantity_reserved = random.randint(0, max(0, qty_on_hand - 5))
                restock_date = (
                    self.end_date + timedelta(days=random.randint(5, 45))
                    if qty_on_hand < 10
                    else None
                )
                self.inventory.append(
                    {
                        "inventory_id": inventory_id,
                        "product_id": product["product_id"],
                        "location_code": location_code,
                        "quantity_on_hand": qty_on_hand,
                        "quantity_reserved": quantity_reserved,
                        "restock_date": restock_date.isoformat(sep=" ")
                        if restock_date
                        else None,
                        "updated_at": self.end_date.isoformat(sep=" "),
                    }
                )
                inventory_id += 1

    def generate_coupons(self) -> None:
        for coupon_id in range(1, NUM_COUPONS + 1):
            discount_type = self.weighted_choice(
                [("percent", 0.6), ("fixed", 0.3), ("shipping", 0.1)]
            )
            if discount_type == "percent":
                discount_value = random.choice([5, 10, 15, 20, 25])
            elif discount_type == "fixed":
                discount_value = random.choice([5, 10, 15, 25, 50])
            else:
                discount_value = random.choice([5, 10])

            starts_at = self.random_datetime()
            expires_at = starts_at + timedelta(days=random.randint(30, 365))
            coupon = {
                "coupon_id": coupon_id,
                "code": f"SAVE{1000 + coupon_id}",
                "description": self.fake.sentence(),
                "discount_type": discount_type,
                "discount_value": discount_value,
                "max_redemptions": random.choice([None, random.randint(100, 5000)]),
                "per_customer_limit": random.choice([None, 1, 2, 3]),
                "min_order_total": random.choice([None, 50.0, 100.0, 150.0]),
                "starts_at": starts_at.isoformat(sep=" "),
                "expires_at": expires_at.isoformat(sep=" "),
                "coupon_status": self.weighted_choice(
                    [("active", 0.7), ("expired", 0.25), ("suspended", 0.05)]
                ),
                "created_at": starts_at.isoformat(sep=" "),
            }
            self.coupons.append(coupon)

    def generate_orders(self) -> None:
        inactive_customer_ids = set(
            random.sample(
                range(1, NUM_CUSTOMERS + 1), int(NUM_CUSTOMERS * 0.2)
            )
        )
        eligible_customers = [
            cid for cid in range(1, NUM_CUSTOMERS + 1) if cid not in inactive_customer_ids
        ]

        for order_id in range(1, NUM_ORDERS + 1):
            customer_id = random.choice(eligible_customers)
            address_ids = self.customer_addresses[customer_id]
            shipping_address_id = random.choice(address_ids)
            billing_address_id = random.choice(address_ids)
            placed_at = self.random_datetime()

            status_roll = random.random()
            if status_roll < 0.1:
                order_status = "cancelled"
                fulfillment_status = "unfulfilled"
                payment_status = self.weighted_choice(
                    [("unpaid", 0.4), ("refunded", 0.3), ("paid", 0.3)]
                )
                cancelled_at = placed_at + timedelta(days=random.randint(0, 10))
                fulfilled_at = None
            elif status_roll < 0.65:
                order_status = "fulfilled"
                fulfillment_status = self.weighted_choice(
                    [("fulfilled", 0.85), ("partial", 0.15)]
                )
                payment_status = self.weighted_choice(
                    [("paid", 0.8), ("partially_refunded", 0.15), ("refunded", 0.05)]
                )
                cancelled_at = None
                fulfilled_at = placed_at + timedelta(days=random.randint(2, 14))
            elif status_roll < 0.85:
                order_status = "paid"
                fulfillment_status = "in_progress"
                payment_status = "paid"
                cancelled_at = None
                fulfilled_at = None
            else:
                order_status = "pending"
                fulfillment_status = "unfulfilled"
                payment_status = "unpaid"
                cancelled_at = None
                fulfilled_at = None

            shipping_amount = round(random.choice([0, 4.99, 7.99, 9.99, 14.99]), 2)
            order = {
                "order_id": order_id,
                "customer_id": customer_id,
                "shipping_address_id": shipping_address_id,
                "billing_address_id": billing_address_id,
                "order_number": f"ORD-{order_id:07d}",
                "order_status": order_status,
                "payment_status": payment_status,
                "fulfillment_status": fulfillment_status,
                "subtotal_amount": 0.0,
                "discount_amount": 0.0,
                "tax_amount": 0.0,
                "shipping_amount": shipping_amount,
                "total_amount": 0.0,
                "currency": "USD",
                "placed_at": placed_at.isoformat(sep=" "),
                "cancelled_at": cancelled_at.isoformat(sep=" ") if cancelled_at else None,
                "fulfilled_at": fulfilled_at.isoformat(sep=" ") if fulfilled_at else None,
                "updated_at": (fulfilled_at or placed_at).isoformat(sep=" "),
            }
            self.orders.append(order)

    def generate_order_items(self) -> None:
        order_item_id = 1
        for order in self.orders:
            num_items = random.randint(1, 6)
            for _ in range(num_items):
                product = random.choice(self.products)
                quantity = random.randint(1, 5)
                unit_price = round(product["base_price"] * random.uniform(0.8, 1.2), 2)
                line_subtotal = unit_price * quantity
                line_discount = round(line_subtotal * random.choice([0, 0.05, 0.1]), 2)
                taxable_amount = line_subtotal - line_discount
                tax_amount = round(taxable_amount * 0.08, 2)
                total_amount = round(taxable_amount + tax_amount, 2)

                item = {
                    "order_item_id": order_item_id,
                    "order_id": order["order_id"],
                    "product_id": product["product_id"],
                    "sku": product["sku"],
                    "product_name": product["name"],
                    "quantity": quantity,
                    "unit_price": unit_price,
                    "discount_amount": line_discount,
                    "tax_amount": tax_amount,
                    "total_amount": total_amount,
                }
                self.order_items.append(item)
                self.order_items_lookup[order["order_id"]].append(order_item_id)
                order_item_id += 1

                fin = self.order_financials[order["order_id"]]
                fin["subtotal"] += line_subtotal
                fin["discount"] += line_discount
                fin["tax"] += tax_amount

    def generate_order_coupons(self) -> None:
        eligible_orders = [
            order for order in self.orders if order["order_status"] != "cancelled"
        ]
        num_coupon_orders = int(len(eligible_orders) * 0.2)
        coupon_orders = random.sample(eligible_orders, num_coupon_orders)

        for order in coupon_orders:
            coupon = random.choice(self.coupons)
            subtotal = self.order_financials[order["order_id"]]["subtotal"]
            if subtotal <= 0:
                continue
            if coupon["discount_type"] == "percent":
                discount_value = round(subtotal * (coupon["discount_value"] / 100), 2)
            elif coupon["discount_type"] == "fixed":
                discount_value = min(subtotal, coupon["discount_value"])
            else:  # shipping
                discount_value = min(order["shipping_amount"], coupon["discount_value"])

            if discount_value <= 0:
                continue

            self.order_coupons.append(
                {
                    "order_coupon_id": len(self.order_coupons) + 1,
                    "order_id": order["order_id"],
                    "coupon_id": coupon["coupon_id"],
                    "customer_id": order["customer_id"],
                    "applied_amount": round(discount_value, 2),
                    "applied_at": order["placed_at"],
                }
            )
            self.order_financials[order["order_id"]]["discount"] += discount_value

    def finalize_orders(self) -> None:
        for order in self.orders:
            fin = self.order_financials[order["order_id"]]
            subtotal = round(fin["subtotal"], 2)
            discount = round(fin["discount"], 2)
            tax = round(fin["tax"], 2)
            shipping = round(order["shipping_amount"], 2)
            total = max(round(subtotal - discount + tax + shipping, 2), 0.0)

            order["subtotal_amount"] = subtotal
            order["discount_amount"] = discount
            order["tax_amount"] = tax
            order["total_amount"] = total

    def generate_payments(self) -> None:
        payment_id = 1
        for order in self.orders:
            primary_payment = self.create_payment_record(order, payment_id)
            self.payments.append(primary_payment)
            self.payments_by_order[order["order_id"]].append(payment_id)
            payment_id += 1

            if order["payment_status"] in ("pending", "unpaid"):
                continue

            if random.random() < 0.05:
                retry_payment = self.create_payment_record(order, payment_id, retry=True)
                self.payments.append(retry_payment)
                self.payments_by_order[order["order_id"]].append(payment_id)
                payment_id += 1

    def create_payment_record(
        self, order: Dict, payment_id: int, retry: bool = False
    ) -> Dict:
        placed_dt = datetime.fromisoformat(order["placed_at"])
        method = random.choice(["card", "paypal", "apple_pay", "bank_transfer"])
        base_status = order["payment_status"]
        if retry and base_status in ("unpaid", "pending"):
            status = random.choice(["authorized", "failed"])
        else:
            status = self.weighted_choice(
                [
                    (base_status, 0.7),
                    ("authorized", 0.1),
                    ("captured", 0.1),
                    ("failed", 0.1),
                ]
            )

        authorized_at = placed_dt + timedelta(hours=random.randint(1, 24))
        captured_at = (
            authorized_at + timedelta(hours=random.randint(1, 48))
            if status in ("captured", "paid", "authorized")
            else None
        )
        failed_at = (
            authorized_at + timedelta(minutes=random.randint(10, 180))
            if status == "failed"
            else None
        )
        if status in ("refunded", "partially_refunded"):
            refund_base = captured_at or authorized_at
            refunded_at = refund_base + timedelta(days=random.randint(1, 60))
        else:
            refunded_at = None

        return {
            "payment_id": payment_id,
            "order_id": order["order_id"],
            "payment_method": method,
            "transaction_ref": f"TX-{payment_id:09d}",
            "amount": order["total_amount"],
            "payment_status": status,
            "authorized_at": authorized_at.isoformat(sep=" "),
            "captured_at": captured_at.isoformat(sep=" ") if captured_at else None,
            "failed_at": failed_at.isoformat(sep=" ") if failed_at else None,
            "refunded_at": refunded_at.isoformat(sep=" ") if refunded_at else None,
            "created_at": order["placed_at"],
        }

    def generate_shipments(self) -> None:
        shipment_id = 1
        tracking_event_id = 1
        for order in self.orders:
            if order["order_status"] == "cancelled":
                continue
            if random.random() > 0.75:
                continue

            shipment_status = self.weighted_choice(
                [
                    ("pending", 0.1),
                    ("packed", 0.1),
                    ("in_transit", 0.3),
                    ("delivered", 0.4),
                    ("returned", 0.1),
                ]
            )

            placed_dt = datetime.fromisoformat(order["placed_at"])
            shipped_at = placed_dt + timedelta(days=random.randint(1, 5))
            delivered_at = (
                shipped_at + timedelta(days=random.randint(2, 6))
                if shipment_status in ("in_transit", "delivered", "returned")
                else None
            )
            cancelled_at = (
                shipped_at + timedelta(days=1) if shipment_status == "pending" else None
            )

            tracking_number = f"TRK{shipment_id:08d}"
            shipment = {
                "shipment_id": shipment_id,
                "order_id": order["order_id"],
                "carrier": random.choice(["UPS", "FedEx", "USPS", "DHL"]),
                "tracking_number": tracking_number,
                "shipment_status": shipment_status,
                "shipped_at": shipped_at.isoformat(sep=" "),
                "delivered_at": delivered_at.isoformat(sep=" ")
                if delivered_at
                else None,
                "cancelled_at": cancelled_at.isoformat(sep=" ")
                if cancelled_at
                else None,
                "created_at": shipped_at.isoformat(sep=" "),
            }
            self.shipments.append(shipment)
            self.shipments_by_order[order["order_id"]].append(shipment_id)

            events = self.shipment_events_for_status(
                tracking_event_id, shipment_id, shipment_status, shipped_at, delivered_at
            )
            self.shipment_tracking.extend(events)
            tracking_event_id += len(events)
            shipment_id += 1

    def shipment_events_for_status(
        self,
        next_event_id: int,
        shipment_id: int,
        status: str,
        shipped_at: datetime,
        delivered_at: datetime | None,
    ) -> List[Dict]:
        steps: List[str] = ["label_created", "picked_up", "in_transit"]
        if status in ("delivered", "returned"):
            steps.append("out_for_delivery")
            steps.append("delivered" if status == "delivered" else "returned_to_sender")
        elif status == "in_transit":
            steps.append("hub_arrival")
        events = []
        current_time = shipped_at - timedelta(hours=12)
        for idx, step in enumerate(steps):
            current_time += timedelta(hours=random.randint(6, 30))
            if delivered_at and idx == len(steps) - 1:
                current_time = delivered_at
            events.append(
                {
                    "tracking_event_id": next_event_id + idx,
                    "shipment_id": shipment_id,
                    "status": step,
                    "location": self.fake.city(),
                    "occurred_at": current_time.isoformat(sep=" "),
                    "details": self.fake.sentence(),
                }
            )
        if status == "pending":
            events = events[:1]
        return events

    def generate_refunds(self) -> None:
        refund_id = 1
        for order in self.orders:
            if not self.payments_by_order[order["order_id"]]:
                continue
            if random.random() > 0.08:
                continue
            payment_id = random.choice(self.payments_by_order[order["order_id"]])
            item_ids = self.order_items_lookup[order["order_id"]]
            order_item_id = random.choice(item_ids) if item_ids else None
            refund_amount = round(order["total_amount"] * random.uniform(0.1, 0.9), 2)
            requested_at = datetime.fromisoformat(order["placed_at"]) + timedelta(
                days=random.randint(5, 60)
            )
            processed_at = requested_at + timedelta(days=random.randint(1, 14))
            refund_status = self.weighted_choice(
                [
                    ("pending", 0.2),
                    ("approved", 0.4),
                    ("denied", 0.1),
                    ("processed", 0.3),
                ]
            )
            cancelled_at = (
                processed_at + timedelta(days=1)
                if refund_status == "denied"
                else None
            )
            self.refunds.append(
                {
                    "refund_id": refund_id,
                    "payment_id": payment_id,
                    "order_item_id": order_item_id,
                    "refund_amount": refund_amount,
                    "refund_reason": random.choice(
                        [
                            "Damaged item",
                            "Not as described",
                            "Arrived late",
                            "Customer remorse",
                        ]
                    ),
                    "refund_status": refund_status,
                    "requested_at": requested_at.isoformat(sep=" "),
                    "processed_at": processed_at.isoformat(sep=" "),
                    "cancelled_at": cancelled_at.isoformat(sep=" ")
                    if cancelled_at
                    else None,
                }
            )
            refund_id += 1

    def generate_cart_events_and_page_views(self) -> None:
        cart_event_id = 1
        page_view_id = 1
        session_templates = [
            f"sess-{self.fake.uuid4()}" for _ in range(int(NUM_CUSTOMERS * 1.5))
        ]

        for session_id in session_templates:
            customer_id = random.choice([None] + list(range(1, NUM_CUSTOMERS + 1)))
            if random.random() < 0.5:
                customer_id = None

            num_events = random.randint(1, 5)
            for _ in range(num_events):
                product = random.choice(self.products)
                event_type = self.weighted_choice([("add", 0.7), ("remove", 0.3)])
                self.cart_events.append(
                    {
                        "cart_event_id": cart_event_id,
                        "customer_id": customer_id,
                        "session_id": session_id,
                        "product_id": product["product_id"],
                        "event_type": event_type,
                        "quantity": random.randint(1, 3),
                        "occurred_at": self.random_datetime().isoformat(sep=" "),
                        "metadata": json.dumps(
                            {"channel": random.choice(["web", "ios", "android"])}
                        ),
                    }
                )
                cart_event_id += 1

            num_views = random.randint(1, 8)
            for _ in range(num_views):
                self.page_views.append(
                    {
                        "page_view_id": page_view_id,
                        "customer_id": customer_id,
                        "session_id": session_id,
                        "page_url": self.fake.url(),
                        "referrer": self.fake.url(),
                        "user_agent": self.fake.user_agent(),
                        "device_type": random.choice(
                            ["desktop", "mobile", "tablet"]
                        ),
                        "occurred_at": self.random_datetime().isoformat(sep=" "),
                    }
                )
                page_view_id += 1

    def generate_product_reviews(self) -> None:
        delivered_order_ids = {
            shipment["order_id"]
            for shipment in self.shipments
            if shipment["shipment_status"] == "delivered"
        }
        seen_pairs = set()
        review_id = 1
        for order in self.orders:
            if order["order_id"] not in delivered_order_ids:
                continue
            if random.random() > 0.2:
                continue
            item_ids = self.order_items_lookup[order["order_id"]]
            if not item_ids:
                continue
            item_id = random.choice(item_ids)
            item = self.order_items[item_id - 1]
            pair = (order["customer_id"], item["product_id"])
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)
            created_at = datetime.fromisoformat(order["placed_at"]) + timedelta(
                days=random.randint(7, 60)
            )
            published = created_at + timedelta(days=random.randint(1, 10))
            review_status = self.weighted_choice(
                [("pending", 0.2), ("published", 0.7), ("rejected", 0.1)]
            )
            self.product_reviews.append(
                {
                    "review_id": review_id,
                    "order_item_id": item["order_item_id"],
                    "customer_id": order["customer_id"],
                    "product_id": item["product_id"],
                    "rating": random.randint(1, 5),
                    "title": self.fake.sentence(),
                    "body": self.fake.paragraph(),
                    "review_status": review_status,
                    "created_at": created_at.isoformat(sep=" "),
                    "published_at": published.isoformat(sep=" ")
                    if review_status == "published"
                    else None,
                }
            )
            review_id += 1

    def generate_support_data(self) -> None:
        ticket_id = 1
        message_id = 1
        for _ in range(int(NUM_CUSTOMERS * 0.3)):
            customer_id = random.randint(1, NUM_CUSTOMERS)
            order = random.choice(self.orders) if random.random() < 0.5 else None
            created_at = self.random_datetime()
            ticket_status = self.weighted_choice(
                [("open", 0.4), ("pending", 0.2), ("resolved", 0.3), ("closed", 0.1)]
            )
            closed_at = (
                created_at + timedelta(days=random.randint(1, 10))
                if ticket_status in ("resolved", "closed")
                else None
            )
            ticket = {
                "ticket_id": ticket_id,
                "customer_id": customer_id,
                "order_id": order["order_id"] if order else None,
                "subject": self.fake.sentence(),
                "ticket_status": ticket_status,
                "priority": self.weighted_choice(
                    [("low", 0.2), ("normal", 0.6), ("high", 0.15), ("urgent", 0.05)]
                ),
                "assigned_agent_id": random.randint(1, 200),
                "created_at": created_at.isoformat(sep=" "),
                "updated_at": (closed_at or created_at).isoformat(sep=" "),
                "closed_at": closed_at.isoformat(sep=" ") if closed_at else None,
            }
            self.support_tickets.append(ticket)

            num_messages = random.randint(2, 5)
            last_time = created_at
            for msg_idx in range(num_messages):
                last_time += timedelta(hours=random.randint(1, 48))
                sender_type = "customer" if msg_idx % 2 == 0 else "agent"
                self.support_messages.append(
                    {
                        "message_id": message_id,
                        "ticket_id": ticket_id,
                        "sender_type": sender_type,
                        "sender_id": customer_id
                        if sender_type == "customer"
                        else random.randint(1, 200),
                        "body": self.fake.paragraph(),
                        "attachment_url": None,
                        "created_at": last_time.isoformat(sep=" "),
                    }
                )
                message_id += 1
            ticket_id += 1

    # --------------------------------------------------------------------- #
    # Helpers
    # --------------------------------------------------------------------- #
    def random_datetime(self) -> datetime:
        delta = self.end_date - self.start_date
        seconds = random.randint(0, int(delta.total_seconds()))
        return self.start_date + timedelta(seconds=seconds)

    @staticmethod
    def weighted_choice(options: Sequence[tuple[str, float]]) -> str:
        total = sum(weight for _, weight in options)
        r = random.uniform(0, total)
        upto = 0.0
        for option, weight in options:
            if upto + weight >= r:
                return option
            upto += weight
        return options[-1][0]

    def write_all(self) -> None:
        datasets = {
            "customers": (self.customers, list(self.customers[0].keys())),
            "addresses": (self.addresses, list(self.addresses[0].keys())),
            "suppliers": (self.suppliers, list(self.suppliers[0].keys())),
            "product_categories": (
                self.product_categories,
                list(self.product_categories[0].keys()),
            ),
            "products": (self.products, list(self.products[0].keys())),
            "product_category_map": (
                self.product_category_map,
                ["product_id", "category_id", "primary_flag"],
            ),
            "inventory": (self.inventory, list(self.inventory[0].keys())),
            "coupons": (self.coupons, list(self.coupons[0].keys())),
            "orders": (self.orders, list(self.orders[0].keys())),
            "order_items": (self.order_items, list(self.order_items[0].keys())),
            "payments": (self.payments, list(self.payments[0].keys())),
            "refunds": (self.refunds, list(self.refunds[0].keys()))
            if self.refunds
            else ([], []),
            "shipments": (self.shipments, list(self.shipments[0].keys()))
            if self.shipments
            else ([], []),
            "shipment_tracking": (
                self.shipment_tracking,
                list(self.shipment_tracking[0].keys()),
            )
            if self.shipment_tracking
            else ([], []),
            "order_coupons": (self.order_coupons, list(self.order_coupons[0].keys()))
            if self.order_coupons
            else ([], []),
            "cart_events": (self.cart_events, list(self.cart_events[0].keys())),
            "page_views": (self.page_views, list(self.page_views[0].keys())),
            "product_reviews": (
                self.product_reviews,
                list(self.product_reviews[0].keys()),
            )
            if self.product_reviews
            else ([], []),
            "support_tickets": (
                self.support_tickets,
                list(self.support_tickets[0].keys()),
            )
            if self.support_tickets
            else ([], []),
            "support_messages": (
                self.support_messages,
                list(self.support_messages[0].keys()),
            )
            if self.support_messages
            else ([], []),
        }

        for name, (rows, headers) in datasets.items():
            path = self.data_dir / f"{name}.csv"
            if not rows:
                path.touch()
                self.summary_counts[name] = 0
                continue
            with path.open("w", newline="", encoding="utf-8") as fp:
                writer = csv.DictWriter(fp, fieldnames=headers)
                writer.writeheader()
                writer.writerows(rows)
            self.summary_counts[name] = len(rows)

    def print_summary(self) -> None:
        print("Synthetic data generation complete.\n")
        print(f"{'Table':25s} {'Rows':>10s}")
        print("-" * 37)
        for name in sorted(self.summary_counts):
            print(f"{name:25s} {self.summary_counts[name]:10d}")


def main() -> None:
    root_dir = Path(__file__).resolve().parents[1]
    data_dir = root_dir / "data_raw"
    generator = EcommerceDataGenerator(data_dir)
    generator.run()


if __name__ == "__main__":
    main()

