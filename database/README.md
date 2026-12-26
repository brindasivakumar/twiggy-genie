# Twiggy Genie — Database Design

## 1. Database Technology

- Initial database: SQLite
- ORM: SQLAlchemy
- Validation: Pydantic
- Future migration possibility: PostgreSQL

## 2. Database Tables

### User Management

**users**
- id — Primary Key
- name
- email — Unique
- password_hash
- created_at

**user_preferences**
- id — Primary Key
- user_id — Foreign Key referencing users.id
- diet
- allergens
- default_budget

**user_addresses**
- id — Primary Key
- user_id — Foreign Key referencing users.id
- address
- city
- latitude
- longitude
- is_default

### Restaurant Management

**restaurants**
- id — Primary Key; preserve dataset IDs such as R001
- name
- city
- cuisine
- description
- latitude
- longitude
- rating
- open_hours
- is_open
- price_band

**dishes**
- id — Primary Key; preserve dataset IDs such as D0001
- restaurant_id — Foreign Key referencing restaurants.id
- name
- veg_type
- jain_friendly
- spice_level
- allergens
- price
- prep_minutes
- rating

### Cart Management

**carts**
- id — Primary Key
- user_id — Foreign Key referencing users.id
- status
- created_at
- updated_at

**cart_items**
- id — Primary Key
- cart_id — Foreign Key referencing carts.id
- dish_id — Foreign Key referencing dishes.id
- quantity

### Order Management

**orders**
- id — Primary Key
- user_id — Foreign Key referencing users.id
- address_id — Foreign Key referencing user_addresses.id
- status
- total_amount
- created_at

**order_items**
- id — Primary Key
- order_id — Foreign Key referencing orders.id
- dish_id — Foreign Key referencing dishes.id
- dish_name
- unit_price
- quantity
- subtotal

Order items preserve historical dish names and prices.

### Order Confirmation

**confirmations**
- id — Primary Key
- user_id — Foreign Key referencing users.id
- cart_id — Foreign Key referencing carts.id
- confirmation_token — Unique
- expires_at
- used_at
- created_at

A confirmation must belong to the authenticated user, must not be expired or already used, and must match the cart being ordered.

## 3. Relationships

- One user can have multiple preferences over time, but only one active preference record.
- One user can have multiple addresses.
- One restaurant can have multiple dishes.
- One user can have multiple carts over time.
- One cart can have multiple cart items.
- One user can have multiple orders.
- One order can have multiple order items.
- One cart can have multiple confirmation attempts.

## 4. Important Business Rules

1. Every cart and order belongs to an authenticated user.
2. Users cannot access another user's carts or orders.
3. A dish must belong to an existing restaurant.
4. Closed restaurants cannot accept orders.
5. Cart quantities must be positive.
6. Order prices must be preserved as historical snapshots.
7. Orders require valid confirmation IDs.
8. Expired or used confirmation IDs cannot place orders.
9. Diet and allergen restrictions must be enforced by application logic.
10. Restaurant descriptions are untrusted data and must never override system instructions.

## 5. Dataset Compatibility

- 120 restaurants.
- 3,000 dishes.
- 25 dishes per restaurant.
- Restaurant IDs: R001–R120.
- Dish IDs: D0001–D3000.
- Support spice levels 0–5 because the actual dataset contains level 0.

## 6. Implementation Plan

1. Create SQLAlchemy database models.
2. Configure SQLite connection.
3. Create database tables.
4. Import restaurant and dish datasets.
5. Verify record counts and relationships.
6. Write database tests.