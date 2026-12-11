-- Orders: an immutable record of what the customer bought.

CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    public_token TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL DEFAULT 'placed' CHECK (status IN (
        'placed', 'accepted', 'preparing', 'ready', 'out_for_delivery', 'completed', 'cancelled'
    )),
    fulfillment TEXT NOT NULL CHECK (fulfillment IN ('pickup', 'delivery')),
    contact_name TEXT NOT NULL,
    contact_email TEXT NOT NULL,
    contact_phone TEXT NOT NULL DEFAULT '',
    delivery_address_line1 TEXT,
    delivery_address_line2 TEXT,
    delivery_city TEXT,
    delivery_postal_code TEXT,
    delivery_instructions TEXT,
    notes TEXT NOT NULL DEFAULT '',
    subtotal_cents INTEGER NOT NULL CHECK (subtotal_cents >= 0),
    discount_cents INTEGER NOT NULL DEFAULT 0 CHECK (discount_cents >= 0),
    tax_cents INTEGER NOT NULL DEFAULT 0 CHECK (tax_cents >= 0),
    delivery_fee_cents INTEGER NOT NULL DEFAULT 0 CHECK (delivery_fee_cents >= 0),
    tip_cents INTEGER NOT NULL DEFAULT 0 CHECK (tip_cents >= 0),
    total_cents INTEGER NOT NULL CHECK (total_cents >= 0),
    promo_code TEXT,
    idempotency_key TEXT UNIQUE,
    placed_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    CHECK (total_cents = subtotal_cents - discount_cents + tax_cents + delivery_fee_cents + tip_cents)
);

CREATE INDEX idx_orders_status_placed_at ON orders (status, placed_at);
CREATE INDEX idx_orders_contact_email ON orders (contact_email);

CREATE TABLE order_items (
    id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    dish_id INTEGER REFERENCES dishes(id) ON DELETE SET NULL,
    dish_name TEXT NOT NULL,
    unit_price_cents INTEGER NOT NULL CHECK (unit_price_cents >= 0),
    quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 50),
    line_total_cents INTEGER NOT NULL CHECK (line_total_cents >= 0),
    special_instructions TEXT NOT NULL DEFAULT '',
    CHECK (line_total_cents = unit_price_cents * quantity)
);

CREATE INDEX idx_order_items_order_id ON order_items (order_id);

CREATE TABLE order_status_history (
    id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    from_status TEXT CHECK (from_status IS NULL OR from_status IN (
        'placed', 'accepted', 'preparing', 'ready', 'out_for_delivery', 'completed', 'cancelled'
    )),
    to_status TEXT NOT NULL CHECK (to_status IN (
        'placed', 'accepted', 'preparing', 'ready', 'out_for_delivery', 'completed', 'cancelled'
    )),
    changed_by TEXT NOT NULL DEFAULT 'system',
    changed_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    note TEXT NOT NULL DEFAULT ''
);

CREATE INDEX idx_order_status_history_order_id ON order_status_history (order_id);
