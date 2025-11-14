-- E-commerce Platform Schema (SQLite)
-- Foreign keys assume PRAGMA foreign_keys = ON.

-- Table overview:
-- customers            : shopper identities and lifecycle state
-- addresses            : shipping/billing addresses tied to customers
-- suppliers            : fulfillment vendors that provide inventory
-- product_categories   : hierarchical taxonomy nodes
-- product_category_map : many-to-many between products and categories
-- products             : sellable catalog entries
-- inventory            : stock positions per product per location
-- orders               : order headers with monetary totals
-- order_items          : order line details
-- coupons              : promotional incentives
-- order_coupons        : coupons applied to orders
-- payments             : payment attempts and their statuses
-- refunds              : refunds tied to payments/order items
-- shipments            : outbound shipments per order
-- shipment_tracking    : carrier scans for each shipment
-- cart_events          : add/remove activity for carts
-- page_views           : browsing telemetry
-- product_reviews      : customer feedback for products
-- support_tickets      : customer service cases
-- support_messages     : threaded communication on tickets

/* Table: customers
   - customer_id INTEGER PRIMARY KEY: surrogate identifier
   - external_id TEXT UNIQUE: optional CRM or identity provider id
   - first_name/last_name TEXT NOT NULL: profile names
   - email TEXT NOT NULL UNIQUE: login + contact
   - phone TEXT: reachable phone number
   - marketing_opt_in INTEGER DEFAULT 0: 1 when marketing consent given
   - customer_status TEXT DEFAULT 'active': active, inactive, banned
   - created_at/updated_at DATETIME: lifecycle timestamps */
CREATE TABLE IF NOT EXISTS customers (
    customer_id        INTEGER PRIMARY KEY,
    external_id        TEXT UNIQUE,
    first_name         TEXT NOT NULL,
    last_name          TEXT NOT NULL,
    email              TEXT NOT NULL UNIQUE,
    phone              TEXT,
    marketing_opt_in   INTEGER NOT NULL DEFAULT 0,
    customer_status    TEXT NOT NULL DEFAULT 'active',
    created_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_customers_status ON customers(customer_status);

/* Table: addresses
   - address_id INTEGER PRIMARY KEY
   - customer_id INTEGER NOT NULL: owner
   - label TEXT: nickname (Home, Office)
   - recipient_name TEXT NOT NULL: person receiving parcel
   - line1/line2/city/state/postal_code/country TEXT: address fields
   - phone TEXT: contact for carrier
   - is_default INTEGER DEFAULT 0: default flag
   - created_at DATETIME: audit */
CREATE TABLE IF NOT EXISTS addresses (
    address_id         INTEGER PRIMARY KEY,
    customer_id        INTEGER NOT NULL REFERENCES customers(customer_id),
    label              TEXT,
    recipient_name     TEXT NOT NULL,
    line1              TEXT NOT NULL,
    line2              TEXT,
    city               TEXT NOT NULL,
    state              TEXT,
    postal_code        TEXT NOT NULL,
    country            TEXT NOT NULL,
    phone              TEXT,
    is_default         INTEGER NOT NULL DEFAULT 0,
    created_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_addresses_customer ON addresses(customer_id, is_default);

/* Table: suppliers
   - supplier_id INTEGER PRIMARY KEY
   - name TEXT NOT NULL: vendor name
   - contact_email/contact_phone TEXT: communication channels
   - address TEXT: HQ or fulfillment location
   - supplier_status TEXT DEFAULT 'active': active, suspended
   - created_at DATETIME */
CREATE TABLE IF NOT EXISTS suppliers (
    supplier_id        INTEGER PRIMARY KEY,
    name               TEXT NOT NULL,
    contact_email      TEXT,
    contact_phone      TEXT,
    address            TEXT,
    supplier_status    TEXT NOT NULL DEFAULT 'active',
    created_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_suppliers_status ON suppliers(supplier_status);

/* Table: product_categories
   - category_id INTEGER PRIMARY KEY
   - parent_category_id INTEGER: self-referential hierarchy
   - name TEXT NOT NULL: display name
   - slug TEXT UNIQUE: URL-friendly identifier
   - category_status TEXT DEFAULT 'active'
   - created_at DATETIME */
CREATE TABLE IF NOT EXISTS product_categories (
    category_id        INTEGER PRIMARY KEY,
    parent_category_id INTEGER REFERENCES product_categories(category_id),
    name               TEXT NOT NULL,
    slug               TEXT NOT NULL UNIQUE,
    category_status    TEXT NOT NULL DEFAULT 'active',
    created_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_product_categories_parent ON product_categories(parent_category_id);

/* Table: products
   - product_id INTEGER PRIMARY KEY
   - supplier_id INTEGER: preferred supplier
   - sku TEXT UNIQUE: inventory control id
   - name/description TEXT: merchandising copy
   - brand TEXT: brand label
   - base_price REAL NOT NULL: list price
   - currency TEXT NOT NULL DEFAULT 'USD'
   - weight_grams REAL: shipping weight
   - product_status TEXT DEFAULT 'active': active, draft, discontinued
   - created_at/updated_at DATETIME */
CREATE TABLE IF NOT EXISTS products (
    product_id         INTEGER PRIMARY KEY,
    supplier_id        INTEGER REFERENCES suppliers(supplier_id),
    sku                TEXT UNIQUE,
    name               TEXT NOT NULL,
    description        TEXT,
    brand              TEXT,
    base_price         REAL NOT NULL,
    currency           TEXT NOT NULL DEFAULT 'USD',
    weight_grams       REAL,
    product_status     TEXT NOT NULL DEFAULT 'active',
    created_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_products_status ON products(product_status);
CREATE INDEX IF NOT EXISTS idx_products_supplier ON products(supplier_id);

/* Table: product_category_map
   - product_id INTEGER NOT NULL
   - category_id INTEGER NOT NULL
   - primary_flag INTEGER DEFAULT 0: marks merchandising default */
CREATE TABLE IF NOT EXISTS product_category_map (
    product_id         INTEGER NOT NULL REFERENCES products(product_id),
    category_id        INTEGER NOT NULL REFERENCES product_categories(category_id),
    primary_flag       INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (product_id, category_id)
);

CREATE INDEX IF NOT EXISTS idx_product_category_map_category ON product_category_map(category_id);

/* Table: inventory
   - inventory_id INTEGER PRIMARY KEY
   - product_id INTEGER NOT NULL
   - location_code TEXT NOT NULL: warehouse or store code
   - quantity_on_hand INTEGER DEFAULT 0
   - quantity_reserved INTEGER DEFAULT 0
   - restock_date DATETIME: when stock expected
   - updated_at DATETIME */
CREATE TABLE IF NOT EXISTS inventory (
    inventory_id       INTEGER PRIMARY KEY,
    product_id         INTEGER NOT NULL REFERENCES products(product_id),
    location_code      TEXT NOT NULL,
    quantity_on_hand   INTEGER NOT NULL DEFAULT 0,
    quantity_reserved  INTEGER NOT NULL DEFAULT 0,
    restock_date       DATETIME,
    updated_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (product_id, location_code)
);

CREATE INDEX IF NOT EXISTS idx_inventory_product ON inventory(product_id);
CREATE INDEX IF NOT EXISTS idx_inventory_location ON inventory(location_code);

/* Table: orders
   - order_id INTEGER PRIMARY KEY
   - customer_id INTEGER NOT NULL
   - shipping_address_id/billing_address_id INTEGER: denormalized refs
   - order_number TEXT UNIQUE: human-readable id
   - order_status TEXT DEFAULT 'pending': pending, paid, fulfilled, cancelled, refunded
   - payment_status TEXT DEFAULT 'unpaid': unpaid, authorized, paid, partially_refunded, refunded
   - fulfillment_status TEXT DEFAULT 'unfulfilled': unfulfilled, partial, fulfilled
   - subtotal_amount REAL NOT NULL
   - discount_amount/tax_amount/shipping_amount REAL DEFAULT 0
   - total_amount REAL NOT NULL
   - currency TEXT DEFAULT 'USD'
   - placed_at/cancelled_at/fulfilled_at DATETIME
   - updated_at DATETIME */
CREATE TABLE IF NOT EXISTS orders (
    order_id           INTEGER PRIMARY KEY,
    customer_id        INTEGER NOT NULL REFERENCES customers(customer_id),
    shipping_address_id INTEGER REFERENCES addresses(address_id),
    billing_address_id  INTEGER REFERENCES addresses(address_id),
    order_number       TEXT NOT NULL UNIQUE,
    order_status       TEXT NOT NULL DEFAULT 'pending',
    payment_status     TEXT NOT NULL DEFAULT 'unpaid',
    fulfillment_status TEXT NOT NULL DEFAULT 'unfulfilled',
    subtotal_amount    REAL NOT NULL,
    discount_amount    REAL NOT NULL DEFAULT 0,
    tax_amount         REAL NOT NULL DEFAULT 0,
    shipping_amount    REAL NOT NULL DEFAULT 0,
    total_amount       REAL NOT NULL,
    currency           TEXT NOT NULL DEFAULT 'USD',
    placed_at          DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    cancelled_at       DATETIME,
    fulfilled_at       DATETIME,
    updated_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_orders_customer ON orders(customer_id);
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(order_status);
CREATE INDEX IF NOT EXISTS idx_orders_number ON orders(order_number);

/* Table: order_items
   - order_item_id INTEGER PRIMARY KEY
   - order_id INTEGER NOT NULL
   - product_id INTEGER NOT NULL
   - sku TEXT: cached for faster reporting
   - product_name TEXT: snapshot of name at purchase time
   - quantity INTEGER NOT NULL
   - unit_price REAL NOT NULL
   - discount_amount/tax_amount REAL DEFAULT 0
   - total_amount REAL NOT NULL */
CREATE TABLE IF NOT EXISTS order_items (
    order_item_id      INTEGER PRIMARY KEY,
    order_id           INTEGER NOT NULL REFERENCES orders(order_id),
    product_id         INTEGER NOT NULL REFERENCES products(product_id),
    sku                TEXT,
    product_name       TEXT,
    quantity           INTEGER NOT NULL,
    unit_price         REAL NOT NULL,
    discount_amount    REAL NOT NULL DEFAULT 0,
    tax_amount         REAL NOT NULL DEFAULT 0,
    total_amount       REAL NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_order_items_order ON order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_order_items_product ON order_items(product_id);

/* Table: coupons
   - coupon_id INTEGER PRIMARY KEY
   - code TEXT UNIQUE: redemption token
   - description TEXT: marketing copy
   - discount_type TEXT: percent, fixed, shipping
   - discount_value REAL NOT NULL
   - max_redemptions INTEGER: global limit
   - per_customer_limit INTEGER: cap per shopper
   - min_order_total REAL: eligibility threshold
   - starts_at/expires_at DATETIME: validity window
   - coupon_status TEXT DEFAULT 'active'
   - created_at DATETIME */
CREATE TABLE IF NOT EXISTS coupons (
    coupon_id          INTEGER PRIMARY KEY,
    code               TEXT NOT NULL UNIQUE,
    description        TEXT,
    discount_type      TEXT NOT NULL,
    discount_value     REAL NOT NULL,
    max_redemptions    INTEGER,
    per_customer_limit INTEGER,
    min_order_total    REAL,
    starts_at          DATETIME,
    expires_at         DATETIME,
    coupon_status      TEXT NOT NULL DEFAULT 'active',
    created_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_coupons_status ON coupons(coupon_status);
CREATE INDEX IF NOT EXISTS idx_coupons_validity ON coupons(starts_at, expires_at);

/* Table: order_coupons
   - order_coupon_id INTEGER PRIMARY KEY
   - order_id INTEGER NOT NULL
   - coupon_id INTEGER NOT NULL
   - customer_id INTEGER NOT NULL: buyer using the coupon
   - applied_amount REAL NOT NULL: discount applied
   - applied_at DATETIME: when coupon was applied */
CREATE TABLE IF NOT EXISTS order_coupons (
    order_coupon_id    INTEGER PRIMARY KEY,
    order_id           INTEGER NOT NULL REFERENCES orders(order_id),
    coupon_id          INTEGER NOT NULL REFERENCES coupons(coupon_id),
    customer_id        INTEGER NOT NULL REFERENCES customers(customer_id),
    applied_amount     REAL NOT NULL,
    applied_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (order_id, coupon_id)
);

CREATE INDEX IF NOT EXISTS idx_order_coupons_coupon ON order_coupons(coupon_id);
CREATE INDEX IF NOT EXISTS idx_order_coupons_customer ON order_coupons(customer_id);

/* Table: payments
   - payment_id INTEGER PRIMARY KEY
   - order_id INTEGER NOT NULL
   - payment_method TEXT: card, paypal, etc.
   - transaction_ref TEXT: PSP identifier
   - amount REAL NOT NULL
   - payment_status TEXT DEFAULT 'pending': pending, authorized, captured, failed, refunded
   - authorized_at/captured_at/failed_at/refunded_at DATETIME: lifecycle
   - created_at DATETIME */
CREATE TABLE IF NOT EXISTS payments (
    payment_id         INTEGER PRIMARY KEY,
    order_id           INTEGER NOT NULL REFERENCES orders(order_id),
    payment_method     TEXT NOT NULL,
    transaction_ref    TEXT,
    amount             REAL NOT NULL,
    payment_status     TEXT NOT NULL DEFAULT 'pending',
    authorized_at      DATETIME,
    captured_at        DATETIME,
    failed_at          DATETIME,
    refunded_at        DATETIME,
    created_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_payments_order ON payments(order_id);
CREATE INDEX IF NOT EXISTS idx_payments_status ON payments(payment_status);

/* Table: refunds
   - refund_id INTEGER PRIMARY KEY
   - payment_id INTEGER NOT NULL
   - order_item_id INTEGER: optional item-level refund
   - refund_amount REAL NOT NULL
   - refund_reason TEXT
   - refund_status TEXT DEFAULT 'pending': pending, approved, denied, processed
   - requested_at/processed_at/cancelled_at DATETIME */
CREATE TABLE IF NOT EXISTS refunds (
    refund_id          INTEGER PRIMARY KEY,
    payment_id         INTEGER NOT NULL REFERENCES payments(payment_id),
    order_item_id      INTEGER REFERENCES order_items(order_item_id),
    refund_amount      REAL NOT NULL,
    refund_reason      TEXT,
    refund_status      TEXT NOT NULL DEFAULT 'pending',
    requested_at       DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    processed_at       DATETIME,
    cancelled_at       DATETIME
);

CREATE INDEX IF NOT EXISTS idx_refunds_payment ON refunds(payment_id);
CREATE INDEX IF NOT EXISTS idx_refunds_status ON refunds(refund_status);

/* Table: shipments
   - shipment_id INTEGER PRIMARY KEY
   - order_id INTEGER NOT NULL
   - carrier TEXT: carrier code
   - tracking_number TEXT UNIQUE
   - shipment_status TEXT DEFAULT 'pending': pending, packed, in_transit, delivered, returned
   - shipped_at/delivered_at/cancelled_at DATETIME
   - created_at DATETIME */
CREATE TABLE IF NOT EXISTS shipments (
    shipment_id        INTEGER PRIMARY KEY,
    order_id           INTEGER NOT NULL REFERENCES orders(order_id),
    carrier            TEXT,
    tracking_number    TEXT UNIQUE,
    shipment_status    TEXT NOT NULL DEFAULT 'pending',
    shipped_at         DATETIME,
    delivered_at       DATETIME,
    cancelled_at       DATETIME,
    created_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_shipments_order ON shipments(order_id);
CREATE INDEX IF NOT EXISTS idx_shipments_status ON shipments(shipment_status);

/* Table: shipment_tracking
   - tracking_event_id INTEGER PRIMARY KEY
   - shipment_id INTEGER NOT NULL
   - status TEXT NOT NULL: event label (picked_up, in_transit, etc.)
   - location TEXT: scan location
   - occurred_at DATETIME NOT NULL
   - details TEXT: free-form description */
CREATE TABLE IF NOT EXISTS shipment_tracking (
    tracking_event_id  INTEGER PRIMARY KEY,
    shipment_id        INTEGER NOT NULL REFERENCES shipments(shipment_id),
    status             TEXT NOT NULL,
    location           TEXT,
    occurred_at        DATETIME NOT NULL,
    details            TEXT
);

CREATE INDEX IF NOT EXISTS idx_shipment_tracking_shipment ON shipment_tracking(shipment_id, occurred_at);

/* Table: cart_events
   - cart_event_id INTEGER PRIMARY KEY
   - customer_id INTEGER: nullable for anonymous carts
   - session_id TEXT: web/app session identifier
   - product_id INTEGER NOT NULL
   - event_type TEXT NOT NULL: add, remove
   - quantity INTEGER NOT NULL
   - occurred_at DATETIME NOT NULL
   - metadata TEXT: JSON payload */
CREATE TABLE IF NOT EXISTS cart_events (
    cart_event_id      INTEGER PRIMARY KEY,
    customer_id        INTEGER REFERENCES customers(customer_id),
    session_id         TEXT,
    product_id         INTEGER NOT NULL REFERENCES products(product_id),
    event_type         TEXT NOT NULL,
    quantity           INTEGER NOT NULL,
    occurred_at        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    metadata           TEXT
);

CREATE INDEX IF NOT EXISTS idx_cart_events_customer ON cart_events(customer_id, occurred_at);
CREATE INDEX IF NOT EXISTS idx_cart_events_session ON cart_events(session_id, occurred_at);

/* Table: page_views
   - page_view_id INTEGER PRIMARY KEY
   - customer_id INTEGER: optional logged-in user
   - session_id TEXT NOT NULL
   - page_url TEXT NOT NULL
   - referrer TEXT: previous URL
   - user_agent TEXT
   - occurred_at DATETIME NOT NULL
   - device_type TEXT */
CREATE TABLE IF NOT EXISTS page_views (
    page_view_id       INTEGER PRIMARY KEY,
    customer_id        INTEGER REFERENCES customers(customer_id),
    session_id         TEXT NOT NULL,
    page_url           TEXT NOT NULL,
    referrer           TEXT,
    user_agent         TEXT,
    device_type        TEXT,
    occurred_at        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_page_views_session ON page_views(session_id, occurred_at);
CREATE INDEX IF NOT EXISTS idx_page_views_customer ON page_views(customer_id, occurred_at);

/* Table: product_reviews
   - review_id INTEGER PRIMARY KEY
   - order_item_id INTEGER NOT NULL: ensures verified purchase
   - customer_id INTEGER NOT NULL
   - product_id INTEGER NOT NULL
   - rating INTEGER CHECK 1..5
   - title/body TEXT: review content
   - review_status TEXT DEFAULT 'pending': pending, published, rejected
   - created_at/published_at DATETIME */
CREATE TABLE IF NOT EXISTS product_reviews (
    review_id          INTEGER PRIMARY KEY,
    order_item_id      INTEGER NOT NULL REFERENCES order_items(order_item_id),
    customer_id        INTEGER NOT NULL REFERENCES customers(customer_id),
    product_id         INTEGER NOT NULL REFERENCES products(product_id),
    rating             INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    title              TEXT,
    body               TEXT,
    review_status      TEXT NOT NULL DEFAULT 'pending',
    created_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at       DATETIME
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_product_reviews_unique ON product_reviews(customer_id, product_id);
CREATE INDEX IF NOT EXISTS idx_product_reviews_product ON product_reviews(product_id, review_status);

/* Table: support_tickets
   - ticket_id INTEGER PRIMARY KEY
   - customer_id INTEGER NOT NULL
   - order_id INTEGER: optional order context
   - subject TEXT NOT NULL
   - ticket_status TEXT DEFAULT 'open': open, pending, resolved, closed
   - priority TEXT DEFAULT 'normal': low, normal, high, urgent
   - assigned_agent_id INTEGER: internal owner
   - created_at/updated_at/closed_at DATETIME */
CREATE TABLE IF NOT EXISTS support_tickets (
    ticket_id          INTEGER PRIMARY KEY,
    customer_id        INTEGER NOT NULL REFERENCES customers(customer_id),
    order_id           INTEGER REFERENCES orders(order_id),
    subject            TEXT NOT NULL,
    ticket_status      TEXT NOT NULL DEFAULT 'open',
    priority           TEXT NOT NULL DEFAULT 'normal',
    assigned_agent_id  INTEGER,
    created_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    closed_at          DATETIME
);

CREATE INDEX IF NOT EXISTS idx_support_tickets_customer ON support_tickets(customer_id);
CREATE INDEX IF NOT EXISTS idx_support_tickets_status ON support_tickets(ticket_status);

/* Table: support_messages
   - message_id INTEGER PRIMARY KEY
   - ticket_id INTEGER NOT NULL
   - sender_type TEXT NOT NULL: customer, agent, system
   - sender_id INTEGER: references staff/customer id in external tables
   - body TEXT NOT NULL
   - attachment_url TEXT: optional file link
   - created_at DATETIME NOT NULL */
CREATE TABLE IF NOT EXISTS support_messages (
    message_id         INTEGER PRIMARY KEY,
    ticket_id          INTEGER NOT NULL REFERENCES support_tickets(ticket_id),
    sender_type        TEXT NOT NULL,
    sender_id          INTEGER,
    body               TEXT NOT NULL,
    attachment_url     TEXT,
    created_at         DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_support_messages_ticket ON support_messages(ticket_id, created_at);

-- End of schema

