"""Owners hold accounts with item allocations, transactions and pairwise return covariances."""

from relationalai.semantics import Model, Date, DateTime, Float, Integer, String

model = Model("Entity Aggregation")

AccountType = model.Concept("AccountType", identify_by={"name": String})

Address = model.Concept("Address", identify_by={"id": Integer})
Address.street_address = model.Property(f"{Address} has {String:street_address}")
Address.city = model.Property(f"{Address} has {String:city}")
Address.state = model.Property(f"{Address} has {String:state}")
Address.zip_code = model.Property(f"{Address} has {Integer:zip_code}")

Owner = model.Concept("Owner", identify_by={"id": Integer})
Owner.full_name = model.Property(f"{Owner} has {String:full_name}")
Owner.email = model.Property(f"{Owner} has {String:email}")
Owner.phone = model.Property(f"{Owner} has {String:phone}")
Owner.external_id = model.Property(f"{Owner} has {Integer:external_id}")
Owner.account_type = model.Property(f"{Owner} has {AccountType:account_type}")
Owner.risk_score = model.Property(f"{Owner} has {Float:risk_score}")
Owner.signup_date = model.Property(f"{Owner} has {String:signup_date}")
Owner.address = model.Property(f"{Owner} lives at {Address:address}")

Account = model.Concept("Account", identify_by={"id": Integer})
Account.account_type = model.Property(f"{Account} has {AccountType:account_type}")
Account.balance = model.Property(f"{Account} has {Float:balance}")
Account.opened_date = model.Property(f"{Account} has {String:opened_date}")
Account.owner = model.Property(f"{Account} owned by {Owner:owner}")

Transaction = model.Concept("Transaction", identify_by={"id": Integer})
Transaction.amount = model.Property(f"{Transaction} has {Float:amount}")
Transaction.merchant = model.Property(f"{Transaction} has {String:merchant}")
Transaction.category = model.Property(f"{Transaction} has {String:category}")
Transaction.timestamp = model.Property(f"{Transaction} has {String:timestamp}")
Transaction.is_flagged = model.Relationship(f"{Transaction} is flagged")
Transaction.owner = model.Property(f"{Transaction} belongs to {Owner:owner}")

Item = model.Concept("Item", identify_by={"id": Integer})
Item.code = model.Property(f"{Item} has {String:code}")
Item.category = model.Property(f"{Item} has {String:category}")
Item.expected_return = model.Property(f"{Item} has {Float:expected_return}")
Item.covar = model.Property(f"{Item:item} and {Item:paired_item} have {Float:covar}")

Collection = model.Concept("Collection", identify_by={"id": Integer})
Collection.name = model.Property(f"{Collection} has {String:name}")
Collection.budget = model.Property(f"{Collection} has {Float:budget}")
Collection.min_return_target = model.Property(f"{Collection} has {Float:min_return_target}")

Allocation = model.Concept("Allocation", identify_by={"id": Integer})
Allocation.quantity = model.Property(f"{Allocation} has {Float:quantity}")
Allocation.unit_price = model.Property(f"{Allocation} has {Float:unit_price}")
Allocation.acquired_date = model.Property(f"{Allocation} has {String:acquired_date}")
Allocation.account = model.Property(f"{Allocation} in {Account:account}")
Allocation.item = model.Property(f"{Allocation} of {Item:item}")

# --- Addresses ---
addresses = model.Table("OPS_DB.PUBLIC.ADDRESSES")
model.define(Address.new(
    id=addresses.ADDRESS_ID,
    street_address=addresses.STREET_ADDRESS,
    city=addresses.CITY,
    state=addresses.STATE,
    zip_code=addresses.ZIP_CODE,
))

# --- Owners ---
owners = model.Table("OPS_DB.PUBLIC.OWNERS")
model.define(Owner.new(
    id=owners.OWNER_ID,
    full_name=owners.FULL_NAME,
    email=owners.EMAIL,
    phone=owners.PHONE,
    external_id=owners.EXTERNAL_ID,
    account_type=AccountType.new(name=owners.ACCOUNT_TYPE),
    risk_score=owners.RISK_SCORE,
    signup_date=owners.SIGNUP_DATE,
    address=Address.lookup(id=owners.ADDRESS_ID),
))

# --- Accounts ---
accounts = model.Table("OPS_DB.PUBLIC.ACCOUNTS")
model.define(Account.new(
    id=accounts.ACCOUNT_ID,
    account_type=AccountType.new(name=accounts.ACCOUNT_TYPE),
    balance=accounts.BALANCE,
    opened_date=accounts.OPENED_DATE,
    owner=Owner.lookup(id=accounts.OWNER_ID),
))

# --- Transactions ---
transactions = model.Table("OPS_DB.PUBLIC.TRANSACTIONS")
model.define(Transaction.new(
    id=transactions.TRANSACTION_ID,
    amount=transactions.AMOUNT,
    merchant=transactions.MERCHANT,
    category=transactions.CATEGORY,
    timestamp=transactions.TIMESTAMP,
    owner=Owner.lookup(id=transactions.OWNER_ID),
))
model.where(transactions.IS_FLAGGED == True).define(
    Transaction.lookup(id=transactions.TRANSACTION_ID).is_flagged()
)

# --- Items ---
items = model.Table("OPS_DB.PUBLIC.ITEMS")
model.define(Item.new(
    id=items.ITEM_ID,
    code=items.CODE,
    category=items.CATEGORY,
    expected_return=items.EXPECTED_RETURN,
))

covariance = model.Table("OPS_DB.PUBLIC.COVARIANCE")
model.define(Item.lookup(id=covariance.ITEM_I).covar(
    Item.lookup(id=covariance.ITEM_J), covariance.COVARIANCE))

# --- Collections ---
collections = model.Table("OPS_DB.PUBLIC.COLLECTIONS")
model.define(Collection.new(
    id=collections.COLLECTION_ID,
    name=collections.NAME,
    budget=collections.BUDGET,
    min_return_target=collections.MIN_RETURN_TARGET,
))

# --- Allocations ---
allocations = model.Table("OPS_DB.PUBLIC.ALLOCATIONS")
model.define(Allocation.new(
    id=allocations.ALLOCATION_ID,
    quantity=allocations.QUANTITY,
    unit_price=allocations.UNIT_PRICE,
    acquired_date=allocations.ACQUIRED_DATE,
    account=Account.lookup(id=allocations.ACCOUNT_ID),
    item=Item.lookup(id=allocations.ITEM_ID),
))
