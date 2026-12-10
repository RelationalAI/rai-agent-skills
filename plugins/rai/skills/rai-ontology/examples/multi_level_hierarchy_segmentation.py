"""A retailer groups locations by geography, products by category and customers by lifetime spend."""

from relationalai.semantics import Float, Integer, Model, String

model = Model("retail_hierarchy")

CountryId = model.Concept("CountryId", extends=[Integer])
Country = model.Concept("Country", identify_by={"id": CountryId})
Country.name = model.Property(f"{Country} has {String:name}")

RegionId = model.Concept("RegionId", extends=[Integer])
Region = model.Concept("Region", identify_by={"id": RegionId})
Region.name = model.Property(f"{Region} has {String:name}")
Region.country = model.Property(f"{Region} is in {Country:country}")

CityId = model.Concept("CityId", extends=[Integer])
City = model.Concept("City", identify_by={"id": CityId})
City.name = model.Property(f"{City} has {String:name}")
City.region = model.Property(f"{City} is in {Region:region}")

LocationId = model.Concept("LocationId", extends=[Integer])
Location = model.Concept("Location", identify_by={"id": LocationId})
Location.city = model.Property(f"{Location} is in {City:city}")

CategoryId = model.Concept("CategoryId", extends=[Integer])
Category = model.Concept("Category", identify_by={"id": CategoryId})
Category.name = model.Property(f"{Category} has {String:name}")

ProductId = model.Concept("ProductId", extends=[Integer])
Product = model.Concept("Product", identify_by={"id": ProductId})
Product.name = model.Property(f"{Product} has {String:name}")
Product.price = model.Property(f"{Product} has {Float:price}")
Product.cost = model.Property(f"{Product} has {Float:cost}")
Product.category = model.Property(f"{Product} belongs to {Category:category}")

CustomerSegment = model.Concept("CustomerSegment", identify_by={"name": String})
model.define(CustomerSegment.new(name="VIP"), CustomerSegment.new(name="High"), CustomerSegment.new(name="Low"))

CustomerId = model.Concept("CustomerId", extends=[Integer])
Customer = model.Concept("Customer", identify_by={"id": CustomerId})
Customer.lifetime_spend = model.Property(f"{Customer} has {Float:lifetime_spend}")
Customer.segment = model.Property(f"{Customer} has segment {CustomerSegment:segment}")
model.where(Customer.lifetime_spend >= 5000).define(
    Customer.segment(CustomerSegment.lookup(name="VIP"))
)
model.where(
    Customer.lifetime_spend >= 1000,
    Customer.lifetime_spend < 5000,
).define(Customer.segment(CustomerSegment.lookup(name="High")))
model.where(Customer.lifetime_spend < 1000).define(
    Customer.segment(CustomerSegment.lookup(name="Low"))
)

# --- Geography ---
country_source = model.data([{"COUNTRY_ID": 1, "COUNTRY_NAME": "United States"}])
model.define(Country.new(id=country_source.COUNTRY_ID, name=country_source.COUNTRY_NAME))

region_source = model.data([
    {"REGION_ID": 5, "REGION_NAME": "West", "COUNTRY_ID": 1},
    {"REGION_ID": 6, "REGION_NAME": "East", "COUNTRY_ID": 1},
])
model.define(Region.new(
    id=region_source.REGION_ID,
    name=region_source.REGION_NAME,
    country=Country.lookup(id=region_source.COUNTRY_ID),
))

city_source = model.data([
    {"CITY_ID": 10, "CITY_NAME": "Seattle", "REGION_ID": 5},
    {"CITY_ID": 20, "CITY_NAME": "Boston", "REGION_ID": 6},
])
model.define(City.new(
    id=city_source.CITY_ID,
    name=city_source.CITY_NAME,
    region=Region.lookup(id=city_source.REGION_ID),
))

# --- Locations ---
location_source = model.data([
    {"LOCATION_ID": 1, "CITY_ID": 10},
    {"LOCATION_ID": 2, "CITY_ID": 10},
    {"LOCATION_ID": 3, "CITY_ID": 20},
])
model.define(Location.new(
    id=location_source.LOCATION_ID,
    city=City.lookup(id=location_source.CITY_ID),
))

# --- Products ---
product_source = model.data([
    {"PRODUCT_ID": 1, "PRODUCT_NAME": "Wireless Headphones", "SALE_PRICE_USD": 149.0,
     "COST_OF_GOODS_USD": 55.0, "CATEGORY_ID": 100},
    {"PRODUCT_ID": 2, "PRODUCT_NAME": "USB-C Cable", "SALE_PRICE_USD": 12.0,
     "COST_OF_GOODS_USD": 3.0, "CATEGORY_ID": 100},
    {"PRODUCT_ID": 3, "PRODUCT_NAME": "Desk Lamp", "SALE_PRICE_USD": 40.0,
     "COST_OF_GOODS_USD": 9.0, "CATEGORY_ID": 200},
])
model.define(Product.new(
    id=product_source.PRODUCT_ID,
    name=product_source.PRODUCT_NAME,
    price=product_source.SALE_PRICE_USD,
    cost=product_source.COST_OF_GOODS_USD,
    category=Category.new(id=product_source.CATEGORY_ID),
))

# --- Customers ---
customer_source = model.data([
    {"CUSTOMER_ID": 1, "LIFETIME_SPEND": 6200.0},
    {"CUSTOMER_ID": 2, "LIFETIME_SPEND": 2500.0},
    {"CUSTOMER_ID": 3, "LIFETIME_SPEND": 450.0},
])
model.define(Customer.new(id=customer_source.CUSTOMER_ID, lifetime_spend=customer_source.LIFETIME_SPEND))
