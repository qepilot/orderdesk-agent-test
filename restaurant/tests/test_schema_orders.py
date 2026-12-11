import sqlite3

import pytest

from restaurant.db import connect, migrate


@pytest.fixture
def conn(tmp_path):
    c = connect(tmp_path / "orders.db")
    migrate(c)
    c.execute("INSERT INTO categories (id, name, slug) VALUES (1, 'Pizza', 'pizza')")
    c.execute(
        "INSERT INTO dishes (id, category_id, name, slug, price_cents) "
        "VALUES (1, 1, 'Margherita', 'margherita', 900)"
    )
    yield c
    c.close()


def add_order(conn, token="tok-1", status="placed", fulfillment="pickup", total=1000,
              subtotal=1000, discount=0, tax=0, fee=0, tip=0, key=None):
    return conn.execute(
        "INSERT INTO orders (public_token, status, fulfillment, contact_name, contact_email,"
        " subtotal_cents, discount_cents, tax_cents, delivery_fee_cents, tip_cents,"
        " total_cents, idempotency_key) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (token, status, fulfillment, "Test", "test@example.invalid",
         subtotal, discount, tax, fee, tip, total, key),
    ).lastrowid


def add_item(conn, order_id, qty=2, unit=900, line=1800, dish_id=1):
    return conn.execute(
        "INSERT INTO order_items (order_id, dish_id, dish_name, unit_price_cents,"
        " quantity, line_total_cents) VALUES (?,?,?,?,?,?)",
        (order_id, dish_id, "Margherita", unit, qty, line),
    ).lastrowid


def test_dish_price_change_does_not_change_existing_order_line(conn):
    oid = add_order(conn)
    add_item(conn, oid)
    conn.execute("UPDATE dishes SET price_cents = 2000, name = 'Renamed' WHERE id = 1")
    row = conn.execute(
        "SELECT dish_name, unit_price_cents, line_total_cents FROM order_items"
    ).fetchone()
    assert tuple(row) == ("Margherita", 900, 1800)


def test_deleting_dish_keeps_order_line_snapshot_and_nulls_dish_id(conn):
    oid = add_order(conn)
    add_item(conn, oid)
    conn.execute("DELETE FROM dishes WHERE id = 1")
    row = conn.execute("SELECT dish_id, dish_name, unit_price_cents FROM order_items").fetchone()
    assert tuple(row) == (None, "Margherita", 900)


def test_order_totals_that_add_up_can_be_inserted(conn):
    add_order(conn, subtotal=2000, discount=200, tax=150, fee=300, tip=100, total=2350)


def test_order_totals_that_do_not_add_up_are_rejected(conn):
    with pytest.raises(sqlite3.IntegrityError):
        add_order(conn, subtotal=2000, discount=200, tax=150, fee=300, tip=100, total=2351)
    assert conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0] == 0


def test_invalid_order_status_is_rejected(conn):
    with pytest.raises(sqlite3.IntegrityError):
        add_order(conn, status="shipped")


def test_all_documented_order_statuses_are_accepted(conn):
    for i, s in enumerate(
        ["placed", "accepted", "preparing", "ready", "out_for_delivery", "completed", "cancelled"]
    ):
        add_order(conn, token=f"t{i}", status=s)


def test_invalid_fulfillment_is_rejected(conn):
    with pytest.raises(sqlite3.IntegrityError):
        add_order(conn, fulfillment="drone")


def test_public_token_is_unique(conn):
    add_order(conn)
    with pytest.raises(sqlite3.IntegrityError):
        add_order(conn)


def test_idempotency_key_unique_but_nullable(conn):
    add_order(conn, token="a")
    add_order(conn, token="b")
    add_order(conn, token="c", key="k1")
    with pytest.raises(sqlite3.IntegrityError):
        add_order(conn, token="d", key="k1")


@pytest.mark.parametrize("qty", [0, 51, -1])
def test_item_quantity_outside_1_to_50_is_rejected(conn, qty):
    oid = add_order(conn)
    with pytest.raises(sqlite3.IntegrityError):
        add_item(conn, oid, qty=qty, line=900 * qty if qty > 0 else 0)


def test_item_quantity_bounds_1_and_50_are_accepted(conn):
    oid = add_order(conn)
    add_item(conn, oid, qty=1, line=900)
    add_item(conn, oid, qty=50, line=45000)


def test_item_line_total_must_match_price_times_quantity(conn):
    oid = add_order(conn)
    with pytest.raises(sqlite3.IntegrityError):
        add_item(conn, oid, qty=2, line=1700)


def test_item_requires_existing_order(conn):
    with pytest.raises(sqlite3.IntegrityError):
        add_item(conn, 999)


def test_status_history_records_change_and_rejects_bad_status(conn):
    oid = add_order(conn)
    conn.execute(
        "INSERT INTO order_status_history (order_id, from_status, to_status, changed_by, note)"
        " VALUES (?, 'placed', 'accepted', 'staff:1', 'ok')",
        (oid,),
    )
    row = conn.execute("SELECT changed_at FROM order_status_history").fetchone()
    assert row["changed_at"]
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO order_status_history (order_id, from_status, to_status) "
            "VALUES (?, 'placed', 'bogus')",
            (oid,),
        )


def test_indexes_are_present(conn):
    def cols(table):
        out = {}
        for r in conn.execute(f"PRAGMA index_list({table})").fetchall():
            out[r["name"]] = [c["name"] for c in conn.execute(f"PRAGMA index_info({r['name']})")]
        return list(out.values())

    assert ["status", "placed_at"] in cols("orders")
    assert ["contact_email"] in cols("orders")
    assert ["order_id"] in cols("order_items")
    assert ["order_id"] in cols("order_status_history")
