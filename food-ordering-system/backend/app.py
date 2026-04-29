from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr
from typing import List, Optional
from datetime import datetime, timedelta
from jose import JWTError, jwt
from passlib.context import CryptContext
from motor.motor_asyncio import AsyncIOMotorClient
from bson import ObjectId
import random

# Configuration
MONGODB_URL = "mongodb://localhost:27017"
DATABASE_NAME = "food_ordering"
SECRET_KEY = "mysecretkey123456789"
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 30

# Database
client = AsyncIOMotorClient(MONGODB_URL)
db = client[DATABASE_NAME]

# Security
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()

# ============ MODELS ============
class UserCreate(BaseModel):
    name: str
    email: str
    password: str
    phone: Optional[str] = ""

class UserLogin(BaseModel):
    email: str
    password: str

class UserUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None

class Address(BaseModel):
    id: Optional[str] = None
    street: str
    city: str
    state: str
    pincode: str
    label: str = "Home"
    is_default: bool = False

class CartAddItem(BaseModel):
    food_id: str
    quantity: int = 1

class OrderItem(BaseModel):
    food_id: str
    name: str
    restaurant_id: str
    restaurant_name: str
    price: float
    quantity: int

class OrderCreate(BaseModel):
    items: List[OrderItem]
    total_price: float
    address_id: Optional[str] = None
    delivery_address: Optional[dict] = None

class ChatRequest(BaseModel):
    mood: str
    time_of_day: str = None

class AdminCreate(BaseModel):
    email: str
    password: str
    name: str
    secret_key: str

class RestaurantCreate(BaseModel):
    name: str
    email: str
    password: str
    phone: str
    location: str
    cuisine: str
    description: Optional[str] = ""
    image: Optional[str] = ""
    opening_time: str = "10:00"
    closing_time: str = "22:00"
    is_active: bool = True

class RestaurantUpdate(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    cuisine: Optional[str] = None
    description: Optional[str] = None
    image: Optional[str] = None
    opening_time: Optional[str] = None
    closing_time: Optional[str] = None
    is_active: Optional[bool] = None

class FoodCreate(BaseModel):
    name: str
    restaurant_id: str
    restaurant_name: str
    price: float
    image: str
    category: str
    rating: float
    meal_type: str
    mood_tags: List[str]
    price_range: str
    is_available: bool = True
    description: Optional[str] = ""

class FoodUpdate(BaseModel):
    name: Optional[str] = None
    price: Optional[float] = None
    image: Optional[str] = None
    category: Optional[str] = None
    rating: Optional[float] = None
    meal_type: Optional[str] = None
    mood_tags: Optional[List[str]] = None
    price_range: Optional[str] = None
    is_available: Optional[bool] = None
    description: Optional[str] = None

class RestaurantLogin(BaseModel):
    email: str
    password: str

# ============ HELPER FUNCTIONS ============
def verify_password(plain, hashed):
    return pwd_context.verify(plain, hashed)

def get_password_hash(password):
    if len(password) > 72:
        password = password[:72]
    return pwd_context.hash(password)

def create_token(data: dict):
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)

def decode_token(token: str):
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return None

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    payload = decode_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid token")
    user = await db.users.find_one({"_id": ObjectId(payload.get("sub"))})
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user

async def get_current_admin(credentials: HTTPAuthorizationCredentials = Depends(security)):
    user = await get_current_user(credentials)
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return user

async def get_current_restaurant(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    payload = decode_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid token")
    restaurant = await db.restaurants.find_one({"_id": ObjectId(payload.get("sub"))})
    if not restaurant:
        raise HTTPException(status_code=401, detail="Restaurant not found")
    return restaurant

def get_time_based_meal():
    hour = datetime.now().hour
    if 5 <= hour < 11:
        return "breakfast"
    elif 11 <= hour < 16:
        return "lunch"
    elif 16 <= hour < 19:
        return "snacks"
    else:
        return "dinner"

# ============ 25+ RESTAURANTS DATA ============
RESTAURANTS_DATA = [
    {"name": "Moti Mahal Deluxe", "email": "moti@mahal.com", "phone": "+91 9876543210", "location": "Connaught Place, Delhi", "cuisine": "North Indian", "description": "Famous for Butter Chicken since 1920", "image": "https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?w=300", "opening_time": "11:00", "closing_time": "23:00", "rating": 4.8},
    {"name": "Paradise Biryani", "email": "paradise@biryani.com", "phone": "+91 9876543211", "location": "Jubilee Hills, Hyderabad", "cuisine": "Hyderabadi", "description": "Best Biryani in town", "image": "https://images.unsplash.com/photo-1563379091339-03b21f4a2f48?w=300", "opening_time": "11:30", "closing_time": "22:30", "rating": 4.9},
    {"name": "South Indian Delight", "email": "south@delight.com", "phone": "+91 9876543212", "location": "Indiranagar, Bangalore", "cuisine": "South Indian", "description": "Authentic South Indian cuisine", "image": "https://images.unsplash.com/photo-1589301760014-929efae4d9aa?w=300", "opening_time": "07:00", "closing_time": "22:00", "rating": 4.7},
    {"name": "Mumbai Street Food", "email": "mumbai@street.com", "phone": "+91 9876543213", "location": "Bandra, Mumbai", "cuisine": "Street Food", "description": "Famous street food of Mumbai", "image": "https://images.unsplash.com/photo-1606491956689-2ea866880c84?w=300", "opening_time": "16:00", "closing_time": "23:00", "rating": 4.6},
    {"name": "Punjab Kitchen", "email": "punjab@kitchen.com", "phone": "+91 9876543214", "location": "Rajouri Garden, Delhi", "cuisine": "Punjabi", "description": "Rich Punjabi flavors", "image": "https://images.unsplash.com/photo-1505252585461-04db1eb84625?w=300", "opening_time": "12:00", "closing_time": "23:30", "rating": 4.7},
    {"name": "K C Das", "email": "kc@das.com", "phone": "+91 9876543215", "location": "Esplanade, Kolkata", "cuisine": "Bengali Sweets", "description": "Famous for Rasgulla", "image": "https://images.unsplash.com/photo-1589301760014-929efae4d9aa?w=300", "opening_time": "09:00", "closing_time": "21:00", "rating": 4.6},
    {"name": "Domino's Pizza", "email": "dominos@pizza.com", "phone": "+91 9876543216", "location": "Multiple Locations", "cuisine": "Fast Food", "description": "Pizza Delivery Experts", "image": "https://images.unsplash.com/photo-1604382354936-07c5d9983bd3?w=300", "opening_time": "11:00", "closing_time": "23:00", "rating": 4.5},
    {"name": "Haldiram's", "email": "haldirams@sweets.com", "phone": "+91 9876543217", "location": "Multiple Locations", "cuisine": "Indian Sweets", "description": "Traditional Indian snacks", "image": "https://images.unsplash.com/photo-1606491956689-2ea866880c84?w=300", "opening_time": "08:00", "closing_time": "22:00", "rating": 4.6},
    {"name": "Bikanervala", "email": "bikaner@wala.com", "phone": "+91 9876543218", "location": "Karol Bagh, Delhi", "cuisine": "Indian Sweets", "description": "Pure vegetarian sweets", "image": "https://images.unsplash.com/photo-1606491956689-2ea866880c84?w=300", "opening_time": "08:00", "closing_time": "22:00", "rating": 4.5},
    {"name": "Sagar Ratna", "email": "sagar@ratna.com", "phone": "+91 9876543219", "location": "Koramangala, Bangalore", "cuisine": "South Indian", "description": "Authentic South Indian", "image": "https://images.unsplash.com/photo-1589301760014-929efae4d9aa?w=300", "opening_time": "07:00", "closing_time": "23:00", "rating": 4.6},
    {"name": "Mainland China", "email": "mainland@china.com", "phone": "+91 9876543220", "location": "Bandra, Mumbai", "cuisine": "Chinese", "description": "Best Chinese cuisine", "image": "https://images.unsplash.com/photo-1588166524941-3bf61a9c34db?w=300", "opening_time": "12:00", "closing_time": "23:00", "rating": 4.7},
    {"name": "Barbeque Nation", "email": "bbq@nation.com", "phone": "+91 9876543221", "location": "Multiple Locations", "cuisine": "Barbecue", "description": "Live Barbecue", "image": "https://images.unsplash.com/photo-1588166524941-3bf61a9c34db?w=300", "opening_time": "12:00", "closing_time": "23:00", "rating": 4.8},
    {"name": "Theobroma", "email": "theobroma@bakery.com", "phone": "+91 9876543222", "location": "Bandra, Mumbai", "cuisine": "Bakery", "description": "Delicious brownies", "image": "https://images.unsplash.com/photo-1589301760014-929efae4d9aa?w=300", "opening_time": "09:00", "closing_time": "23:00", "rating": 4.7},
    {"name": "Starbucks", "email": "starbucks@coffee.com", "phone": "+91 9876543223", "location": "Multiple Locations", "cuisine": "Cafe", "description": "Premium coffee", "image": "https://images.unsplash.com/photo-1564890369478-c89ca6d9cde9?w=300", "opening_time": "08:00", "closing_time": "23:00", "rating": 4.6},
    {"name": "Cafe Coffee Day", "email": "ccd@coffee.com", "phone": "+91 9876543224", "location": "Multiple Locations", "cuisine": "Cafe", "description": "Coffee and snacks", "image": "https://images.unsplash.com/photo-1564890369478-c89ca6d9cde9?w=300", "opening_time": "08:00", "closing_time": "23:00", "rating": 4.4},
    {"name": "McDonald's", "email": "mcd@burgers.com", "phone": "+91 9876543225", "location": "Multiple Locations", "cuisine": "Fast Food", "description": "Burgers and fries", "image": "https://images.unsplash.com/photo-1568901346375-23c9450c58cd?w=300", "opening_time": "10:00", "closing_time": "23:00", "rating": 4.5},
    {"name": "KFC", "email": "kfc@chicken.com", "phone": "+91 9876543226", "location": "Multiple Locations", "cuisine": "Fast Food", "description": "Fried Chicken", "image": "https://images.unsplash.com/photo-1568901346375-23c9450c58cd?w=300", "opening_time": "11:00", "closing_time": "23:00", "rating": 4.5},
    {"name": "Burger King", "email": "bk@burger.com", "phone": "+91 9876543227", "location": "Multiple Locations", "cuisine": "Fast Food", "description": "Whopper burgers", "image": "https://images.unsplash.com/photo-1568901346375-23c9450c58cd?w=300", "opening_time": "11:00", "closing_time": "23:00", "rating": 4.4},
    {"name": "Pizza Hut", "email": "pizzahut@pizza.com", "phone": "+91 9876543228", "location": "Multiple Locations", "cuisine": "Fast Food", "description": "Pan pizzas", "image": "https://images.unsplash.com/photo-1604382354936-07c5d9983bd3?w=300", "opening_time": "11:00", "closing_time": "23:00", "rating": 4.5},
    {"name": "Subway", "email": "subway@sandwich.com", "phone": "+91 9876543229", "location": "Multiple Locations", "cuisine": "Fast Food", "description": "Fresh sandwiches", "image": "https://images.unsplash.com/photo-1568901346375-23c9450c58cd?w=300", "opening_time": "10:00", "closing_time": "22:00", "rating": 4.3},
    {"name": "Tibetan Kitchen", "email": "tibetan@kitchen.com", "phone": "+91 9876543230", "location": "Majnu Ka Tila, Delhi", "cuisine": "Tibetan", "description": "Momos and Thukpa", "image": "https://images.unsplash.com/photo-1606491956689-2ea866880c84?w=300", "opening_time": "11:00", "closing_time": "22:00", "rating": 4.6},
    {"name": "Coastal Spice", "email": "coastal@spice.com", "phone": "+91 9876543231", "location": "Juhu, Mumbai", "cuisine": "Seafood", "description": "Fresh seafood", "image": "https://images.unsplash.com/photo-1588166524941-3bf61a9c34db?w=300", "opening_time": "12:00", "closing_time": "23:00", "rating": 4.7},
    {"name": "Sharma Chai Wala", "email": "sharma@chai.com", "phone": "+91 9876543232", "location": "Chandni Chowk, Delhi", "cuisine": "Tea & Snacks", "description": "Famous cutting chai", "image": "https://images.unsplash.com/photo-1564890369478-c89ca6d9cde9?w=300", "opening_time": "07:00", "closing_time": "22:00", "rating": 4.5},
    {"name": "Indore Food Junction", "email": "indore@food.com", "phone": "+91 9876543233", "location": "Indore", "cuisine": "Street Food", "description": "Poha and Jalebi", "image": "https://images.unsplash.com/photo-1589301760014-929efae4d9aa?w=300", "opening_time": "08:00", "closing_time": "23:00", "rating": 4.6},
    {"name": "Rajasthan Food House", "email": "rajasthan@food.com", "phone": "+91 9876543234", "location": "Jaipur", "cuisine": "Rajasthani", "description": "Daal Baati Churma", "image": "https://images.unsplash.com/photo-1606491956689-2ea866880c84?w=300", "opening_time": "11:00", "closing_time": "22:00", "rating": 4.7},
]

# ============ FOOD ITEMS DATA (200+ items) ============
FOOD_ITEMS_DATA = []

# Food name generators by cuisine
foods_by_cuisine = {
    "North Indian": ["Butter Chicken", "Dal Makhani", "Paneer Butter Masala", "Rogan Josh", "Chicken Curry", "Garlic Naan", "Tandoori Roti", "Malai Kofta", "Shahi Paneer", "Kadai Chicken", "Chicken Tikka Masala", "Palak Paneer", "Aloo Gobi", "Bhindi Masala", "Egg Curry"],
    "Hyderabadi": ["Chicken Biryani", "Mutton Biryani", "Veg Biryani", "Egg Biryani", "Mirchi Ka Salan", "Double Ka Meetha", "Hyderabadi Haleem", "Bagara Baingan", "Khatti Dal", "Chicken 65"],
    "South Indian": ["Masala Dosa", "Idli Sambhar", "Medu Vada", "Uttapam", "Rava Dosa", "Pongal", "Upma", "Bisibele Bath", "Lemon Rice", "Curd Rice", "Tomato Rice", "Sambar Rice", "Rasam Rice", "Filter Coffee"],
    "Street Food": ["Pani Puri", "Vada Pav", "Pav Bhaji", "Samosa", "Bhel Puri", "Sev Puri", "Dahi Puri", "Kachori", "Aloo Tikki", "Chicken Momos", "Veg Momos", "Chole Kulche", "Frankie", "Roll", "Dabeli"],
    "Punjabi": ["Amritsari Kulcha", "Chole Bhature", "Makki Di Roti", "Sarson Da Saag", "Sweet Lassi", "Butter Naan", "Tandoori Chicken", "Punjabi Kadhi Pakora", "Pindi Chole", "Stuffed Paratha"],
    "Chinese": ["Hakka Noodles", "Gobi Manchurian", "Fried Rice", "Chili Chicken", "Schezwan Noodles", "Spring Rolls", "Hot and Sour Soup", "Sweet Corn Soup", "Manchow Soup", "Chicken Lollipop", "Dragon Chicken", "Kung Pao"],
    "Fast Food": ["Pizza Margherita", "Paneer Pizza", "Chicken Pizza", "Veg Burger", "Chicken Burger", "French Fries", "Chicken Popcorn", "Veg Wrap", "Chicken Wrap", "Cheese Sandwich", "Club Sandwich", "Grilled Sandwich"],
    "Dessert": ["Gulab Jamun", "Rasmalai", "Jalebi", "Vanilla Ice Cream", "Chocolate Ice Cream", "Strawberry Ice Cream", "Brownie", "Chocolate Cake", "Black Forest Cake", "Kulfi", "Falooda", "Rasgulla", "Laddu", "Barfi", "Mysore Pak"],
    "Beverages": ["Masala Chai", "Filter Coffee", "Cold Coffee", "Mango Lassi", "Sweet Lassi", "Jaljeera", "Lemonade", "Buttermilk", "Fresh Lime Soda", "Thandai", "Energy Drink", "Hot Chocolate", "Milkshake", "Fruit Juice"],
    "Seafood": ["Fish Curry", "Prawn Curry", "Fish Fry", "Prawn Fry", "Crab Masala", "Lobster Curry", "Fish Biryani", "Prawn Biryani"],
    "Barbecue": ["Chicken Tikka", "Paneer Tikka", "Seekh Kebab", "Hariyali Kebab", "Malai Tikka", "Tangdi Kebab", "Tandoori Broccoli", "Grilled Fish"],
    "Bakery": ["Chocolate Brownie", "Red Velvet Cake", "Cheesecake", "Croissant", "Danish Pastry", "Muffin", "Cupcake", "Donut"],
    "Cafe": ["Cappuccino", "Latte", "Espresso", "Americano", "Mocha", "Hot Chocolate", "Iced Coffee", "Frappuccino"],
    "Tibetan": ["Chicken Momos", "Veg Momos", "Thukpa", "Thenthuk", "Shabhaley", "Tingmo"],
    "Rajasthani": ["Daal Baati Churma", "Gatte Ki Sabzi", "Ker Sangri", "Laal Maas", "Mohanthal", "Mawa Kachori"],
}

# Generate all food items
for cuisine, foods in foods_by_cuisine.items():
    for food_name in foods:
        categories = {
            "Breakfast": ["Idli", "Dosa", "Paratha", "Poha", "Upma", "Bread", "Omlette"],
            "Lunch": ["Biryani", "Curry", "Thali", "Rice", "Naan", "Roti"],
            "Dinner": ["Pizza", "Burger", "Noodles", "Tandoori", "Grill"],
            "Snacks": ["Momos", "Samosa", "Pav", "Puri", "Tikki", "Roll"],
            "Dessert": ["Ice Cream", "Gulab Jamun", "Cake", "Brownie", "Kulfi"],
            "Beverages": ["Chai", "Coffee", "Lassi", "Juice", "Soda"],
            "Fast Food": ["Pizza", "Burger", "Fries", "Wrap", "Sandwich"],
            "Chinese": ["Noodles", "Manchurian", "Fried Rice", "Soup"],
        }
        
        # Determine category based on food name
        category = "Lunch"
        for cat, keywords in categories.items():
            if any(keyword in food_name for keyword in keywords):
                category = cat
                break
        
        # Determine meal type
        if category == "Breakfast":
            meal_type = "breakfast"
        elif category in ["Lunch", "Main Course"]:
            meal_type = "lunch"
        elif category in ["Snacks", "Fast Food"]:
            meal_type = "snacks"
        else:
            meal_type = "dinner"
        
        # Price range and actual price
        price_range = random.choice(["cheap", "medium", "expensive"])
        if price_range == "cheap":
            price = random.randint(30, 100)
        elif price_range == "medium":
            price = random.randint(100, 250)
        else:
            price = random.randint(250, 500)
        
        rating = round(random.uniform(4.0, 5.0), 1)
        
        FOOD_ITEMS_DATA.append({
            "name": food_name,
            "restaurant_id": "temp",  # Will be replaced after restaurant insertion
            "restaurant_name": cuisine,
            "price": price,
            "image": "https://images.unsplash.com/photo-1588166524941-3bf61a9c34db?w=300",
            "category": category,
            "rating": rating,
            "meal_type": meal_type,
            "mood_tags": ["happy", "normal"],
            "price_range": price_range,
            "is_available": True,
            "description": f"Delicious {food_name} from our restaurant",
        })

# Create app
app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup_event():
    try:
        await db.command("ping")
        print("✅ MongoDB connected!")
        
        # Create admin user if not exists
        admin_exists = await db.users.find_one({"email": "admin@foodiehub.com"})
        if not admin_exists:
            admin_user = {
                "name": "Super Admin",
                "email": "admin@foodiehub.com",
                "password": get_password_hash("admin123"),
                "role": "admin",
                "created_at": datetime.utcnow(),
                "addresses": [],
                "phone": "9999999999"
            }
            await db.users.insert_one(admin_user)
            print("✅ Admin user created! Email: admin@foodiehub.com, Password: admin123")
        
        # Create test user if not exists
        test_user_exists = await db.users.find_one({"email": "user@test.com"})
        if not test_user_exists:
            test_user = {
                "name": "Test User",
                "email": "user@test.com",
                "password": get_password_hash("user123"),
                "role": "user",
                "created_at": datetime.utcnow(),
                "addresses": [],
                "phone": "9876543210"
            }
            await db.users.insert_one(test_user)
            print("✅ Test user created! Email: user@test.com, Password: user123")
        
        # Insert restaurants
        restaurant_count = await db.restaurants.count_documents({})
        print(f"📊 Current restaurants in DB: {restaurant_count}")
        
        restaurant_ids = {}
        if restaurant_count == 0:
            print("🔄 Inserting 25+ restaurants...")
            for rest in RESTAURANTS_DATA:
                rest_dict = {
                    **rest,
                    "password": get_password_hash("restaurant123"),
                    "role": "restaurant",
                    "is_active": True,
                    "orders_completed": 0,
                    "total_revenue": 0,
                    "created_at": datetime.utcnow()
                }
                result = await db.restaurants.insert_one(rest_dict)
                restaurant_ids[rest["name"]] = str(result.inserted_id)
                print(f"   ✅ Added: {rest['name']}")
        else:
            # Fetch existing restaurants to get IDs
            restaurants = await db.restaurants.find({}).to_list(length=100)
            for rest in restaurants:
                restaurant_ids[rest["name"]] = str(rest["_id"])
        
        # Insert foods
        food_count = await db.foods.count_documents({})
        print(f"📊 Current foods in DB: {food_count}")
        
        if food_count == 0:
            print("🔄 Generating 200+ food items...")
            
            # Assign restaurant IDs to foods
            foods_to_insert = []
            for food in FOOD_ITEMS_DATA:
                if food["restaurant_name"] in restaurant_ids:
                    food["restaurant_id"] = restaurant_ids[food["restaurant_name"]]
                    foods_to_insert.append(food)
            
            if foods_to_insert:
                await db.foods.insert_many(foods_to_insert)
                print(f"   ✅ Added {len(foods_to_insert)} food items!")
            else:
                print("   ⚠️ No foods to insert")
        
        # Create indexes
        await db.users.create_index("email", unique=True)
        await db.restaurants.create_index("email", unique=True)
        
        final_restaurant_count = await db.restaurants.count_documents({})
        final_food_count = await db.foods.count_documents({})
        
        print("\n" + "="*50)
        print("📊 FINAL DATABASE STATISTICS")
        print("="*50)
        print(f"   🏪 Restaurants: {final_restaurant_count}")
        print(f"   🍕 Food Items: {final_food_count}")
        print(f"   👤 Users: {await db.users.count_documents({})}")
        print("="*50)
        print("\n🔑 LOGIN CREDENTIALS:")
        print("   Admin: admin@foodiehub.com / admin123")
        print("   Test User: user@test.com / user123")
        print("   Restaurants: any restaurant email / restaurant123")
        print("\n🏪 RESTAURANT LIST (25+):")
        for rest in RESTAURANTS_DATA[:10]:
            print(f"   - {rest['name']} ({rest['cuisine']})")
        print(f"   ... and {len(RESTAURANTS_DATA) - 10} more")
        print("\n✅ Database ready!")
        
    except Exception as e:
        print(f"❌ MongoDB connection error: {e}")

# ============ USER AUTH & PROFILE ============
@app.post("/api/auth/register")
async def register(user: UserCreate):
    existing = await db.users.find_one({"email": user.email})
    if existing:
        raise HTTPException(400, "Email already registered")
    user_dict = user.dict()
    user_dict["password"] = get_password_hash(user.password)
    user_dict["created_at"] = datetime.utcnow()
    user_dict["addresses"] = []
    user_dict["role"] = "user"
    result = await db.users.insert_one(user_dict)
    token = create_token({"sub": str(result.inserted_id)})
    return {"access_token": token, "token_type": "bearer", "user_id": str(result.inserted_id)}

@app.post("/api/auth/login")
async def login(user: UserLogin):
    db_user = await db.users.find_one({"email": user.email})
    if not db_user or not verify_password(user.password, db_user["password"]):
        raise HTTPException(401, "Invalid credentials")
    token = create_token({"sub": str(db_user["_id"])})
    return {"access_token": token, "token_type": "bearer", "user_id": str(db_user["_id"]), "user_name": db_user["name"]}

@app.get("/api/user/profile")
async def get_profile(user=Depends(get_current_user)):
    return {
        "id": str(user["_id"]),
        "name": user["name"],
        "email": user["email"],
        "phone": user.get("phone", ""),
        "addresses": user.get("addresses", [])
    }

@app.put("/api/user/profile")
async def update_profile(update: UserUpdate, user=Depends(get_current_user)):
    update_dict = {k: v for k, v in update.dict().items() if v is not None}
    if update_dict:
        await db.users.update_one({"_id": user["_id"]}, {"$set": update_dict})
    return {"message": "Profile updated"}

# ============ ADDRESS ENDPOINTS ============
@app.post("/api/user/address")
async def add_address(address: Address, user=Depends(get_current_user)):
    address_dict = address.dict()
    address_dict["id"] = str(ObjectId())
    addresses = user.get("addresses", [])
    addresses.append(address_dict)
    await db.users.update_one({"_id": user["_id"]}, {"$set": {"addresses": addresses}})
    return {"message": "Address added", "address": address_dict}

@app.put("/api/user/address/{address_id}")
async def update_address(address_id: str, address: Address, user=Depends(get_current_user)):
    addresses = user.get("addresses", [])
    for i, addr in enumerate(addresses):
        if addr.get("id") == address_id:
            addresses[i] = {**address.dict(), "id": address_id}
            await db.users.update_one({"_id": user["_id"]}, {"$set": {"addresses": addresses}})
            return {"message": "Address updated"}
    raise HTTPException(404, "Address not found")

@app.delete("/api/user/address/{address_id}")
async def delete_address(address_id: str, user=Depends(get_current_user)):
    addresses = user.get("addresses", [])
    addresses = [addr for addr in addresses if addr.get("id") != address_id]
    await db.users.update_one({"_id": user["_id"]}, {"$set": {"addresses": addresses}})
    return {"message": "Address deleted"}

# ============ FOOD ENDPOINTS (USER) ============
@app.get("/api/foods")
async def get_foods():
    foods = await db.foods.find({"is_available": True}).to_list(length=500)
    for f in foods:
        f["id"] = str(f["_id"])
        del f["_id"]
    return foods

@app.get("/api/foods/category/{category}")
async def get_foods_by_category(category: str):
    foods = await db.foods.find({"category": category, "is_available": True}).to_list(length=500)
    for f in foods:
        f["id"] = str(f["_id"])
        del f["_id"]
    return foods

@app.get("/api/foods/restaurant/{restaurant_id}")
async def get_foods_by_restaurant(restaurant_id: str):
    foods = await db.foods.find({"restaurant_id": restaurant_id, "is_available": True}).to_list(length=500)
    for f in foods:
        f["id"] = str(f["_id"])
        del f["_id"]
    return foods

@app.get("/api/restaurants")
async def get_restaurants():
    restaurants = await db.restaurants.find({"is_active": True}).to_list(length=100)
    for r in restaurants:
        r["id"] = str(r["_id"])
        del r["_id"]
        del r["password"]
    return restaurants

# ============ CART ENDPOINTS ============
@app.post("/api/cart/add")
async def add_to_cart(item: CartAddItem, user=Depends(get_current_user)):
    user_id = str(user["_id"])
    cart = await db.carts.find_one({"user_id": user_id})
    if not cart:
        cart = {"user_id": user_id, "items": []}
        await db.carts.insert_one(cart)
    found = False
    for i in cart["items"]:
        if i["food_id"] == item.food_id:
            i["quantity"] += item.quantity
            found = True
            break
    if not found:
        cart["items"].append({"food_id": item.food_id, "quantity": item.quantity})
    await db.carts.update_one({"user_id": user_id}, {"$set": {"items": cart["items"]}})
    return {"message": "Added to cart"}

@app.get("/api/cart")
async def get_cart(user=Depends(get_current_user)):
    user_id = str(user["_id"])
    cart = await db.carts.find_one({"user_id": user_id})
    if not cart:
        return {"items": [], "total": 0}
    items = []
    total = 0
    for i in cart["items"]:
        food = await db.foods.find_one({"_id": ObjectId(i["food_id"])})
        if food:
            items.append({
                "food_id": i["food_id"],
                "name": food["name"],
                "restaurant_id": food.get("restaurant_id"),
                "restaurant_name": food.get("restaurant_name"),
                "price": food["price"],
                "quantity": i["quantity"],
                "image": food["image"]
            })
            total += food["price"] * i["quantity"]
    return {"items": items, "total": total}

@app.delete("/api/cart/remove/{food_id}")
async def remove_from_cart(food_id: str, user=Depends(get_current_user)):
    user_id = str(user["_id"])
    cart = await db.carts.find_one({"user_id": user_id})
    if cart:
        cart["items"] = [i for i in cart["items"] if i["food_id"] != food_id]
        await db.carts.update_one({"user_id": user_id}, {"$set": {"items": cart["items"]}})
    return {"message": "Removed"}

@app.put("/api/cart/update/{food_id}")
async def update_quantity(food_id: str, quantity: int, user=Depends(get_current_user)):
    user_id = str(user["_id"])
    cart = await db.carts.find_one({"user_id": user_id})
    if cart:
        for i in cart["items"]:
            if i["food_id"] == food_id:
                if quantity <= 0:
                    cart["items"].remove(i)
                else:
                    i["quantity"] = quantity
                break
        await db.carts.update_one({"user_id": user_id}, {"$set": {"items": cart["items"]}})
    return {"message": "Updated"}

# ============ ORDER ENDPOINTS ============
@app.post("/api/orders")
async def create_order(order: OrderCreate, user=Depends(get_current_user)):
    address = None
    if order.address_id:
        for addr in user.get("addresses", []):
            if addr.get("id") == order.address_id:
                address = addr
                break
    elif order.delivery_address:
        address = order.delivery_address
    
    new_order = {
        "user_id": str(user["_id"]),
        "items": [item.dict() for item in order.items],
        "total_price": order.total_price,
        "status": "pending",
        "address": address,
        "currency": "INR",
        "created_at": datetime.utcnow()
    }
    result = await db.orders.insert_one(new_order)
    await db.carts.update_one({"user_id": str(user["_id"])}, {"$set": {"items": []}})
    return {"message": "Order placed", "order_id": str(result.inserted_id)}

@app.get("/api/orders")
async def get_orders(user=Depends(get_current_user)):
    orders = await db.orders.find({"user_id": str(user["_id"])}).to_list(length=50)
    for o in orders:
        o["id"] = str(o["_id"])
        del o["_id"]
    return orders

# ============ ADMIN ENDPOINTS ============
@app.post("/api/admin/register")
async def register_admin(admin: AdminCreate):
    if admin.secret_key != "ADMIN_SECRET_123":
        raise HTTPException(403, "Invalid secret key")
    
    existing = await db.users.find_one({"email": admin.email})
    if existing:
        raise HTTPException(400, "Email already registered")
    
    admin_dict = {
        "name": admin.name,
        "email": admin.email,
        "password": get_password_hash(admin.password),
        "role": "admin",
        "created_at": datetime.utcnow(),
        "addresses": [],
        "phone": ""
    }
    result = await db.users.insert_one(admin_dict)
    token = create_token({"sub": str(result.inserted_id)})
    return {"access_token": token, "token_type": "bearer", "user_id": str(result.inserted_id)}

@app.get("/api/admin/dashboard")
async def admin_dashboard(admin=Depends(get_current_admin)):
    total_users = await db.users.count_documents({"role": {"$ne": "admin"}})
    total_foods = await db.foods.count_documents({})
    total_orders = await db.orders.count_documents({})
    total_restaurants = await db.restaurants.count_documents({})
    total_revenue = 0
    
    orders = await db.orders.find().to_list(length=1000)
    for order in orders:
        total_revenue += order.get("total_price", 0)
    
    recent_orders = await db.orders.find().sort("created_at", -1).limit(10).to_list(length=10)
    for o in recent_orders:
        o["id"] = str(o["_id"])
        del o["_id"]
        user = await db.users.find_one({"_id": ObjectId(o["user_id"])})
        o["user_name"] = user.get("name", "Unknown") if user else "Unknown"
    
    category_sales = {}
    monthly_sales = {}
    for order in orders:
        for item in order.get("items", []):
            cat = item.get("category", "Other")
            category_sales[cat] = category_sales.get(cat, 0) + (item.get("price", 0) * item.get("quantity", 1))
        month = order.get("created_at", datetime.utcnow()).strftime("%Y-%m")
        monthly_sales[month] = monthly_sales.get(month, 0) + order.get("total_price", 0)
    
    return {
        "total_users": total_users,
        "total_foods": total_foods,
        "total_orders": total_orders,
        "total_restaurants": total_restaurants,
        "total_revenue": total_revenue,
        "recent_orders": recent_orders,
        "category_sales": category_sales,
        "monthly_sales": monthly_sales
    }

# Admin - User Management
@app.get("/api/admin/users")
async def get_all_users(admin=Depends(get_current_admin)):
    users = await db.users.find({}).to_list(length=1000)
    result = []
    for u in users:
        result.append({
            "id": str(u["_id"]),
            "name": u.get("name", ""),
            "email": u.get("email", ""),
            "phone": u.get("phone", ""),
            "role": u.get("role", "user"),
            "created_at": u.get("created_at")
        })
    return {"users": result}

@app.delete("/api/admin/users/{user_id}")
async def delete_user(user_id: str, admin=Depends(get_current_admin)):
    user = await db.users.find_one({"_id": ObjectId(user_id)})
    if user.get("role") == "admin":
        raise HTTPException(403, "Cannot delete admin users")
    await db.users.delete_one({"_id": ObjectId(user_id)})
    await db.carts.delete_many({"user_id": user_id})
    await db.orders.delete_many({"user_id": user_id})
    return {"message": "User deleted"}

# Admin - Restaurant Management
@app.get("/api/admin/restaurants")
async def get_all_restaurants_admin(admin=Depends(get_current_admin)):
    restaurants = await db.restaurants.find({}).to_list(length=1000)
    result = []
    for r in restaurants:
        result.append({
            "id": str(r["_id"]),
            "name": r.get("name", ""),
            "email": r.get("email", ""),
            "phone": r.get("phone", ""),
            "location": r.get("location", ""),
            "cuisine": r.get("cuisine", ""),
            "description": r.get("description", ""),
            "image": r.get("image", ""),
            "is_active": r.get("is_active", True)
        })
    return {"restaurants": result}

@app.post("/api/admin/restaurants")
async def create_restaurant_admin(restaurant: RestaurantCreate, admin=Depends(get_current_admin)):
    existing = await db.restaurants.find_one({"email": restaurant.email})
    if existing:
        raise HTTPException(400, "Restaurant already exists")
    
    restaurant_dict = restaurant.dict()
    restaurant_dict["password"] = get_password_hash(restaurant.password)
    restaurant_dict["role"] = "restaurant"
    restaurant_dict["created_at"] = datetime.utcnow()
    restaurant_dict["orders_completed"] = 0
    restaurant_dict["total_revenue"] = 0
    
    result = await db.restaurants.insert_one(restaurant_dict)
    return {"message": "Restaurant created", "id": str(result.inserted_id)}

@app.put("/api/admin/restaurants/{restaurant_id}")
async def update_restaurant_admin(restaurant_id: str, update: RestaurantUpdate, admin=Depends(get_current_admin)):
    update_dict = {k: v for k, v in update.dict().items() if v is not None}
    if update_dict:
        await db.restaurants.update_one({"_id": ObjectId(restaurant_id)}, {"$set": update_dict})
    return {"message": "Restaurant updated"}

@app.delete("/api/admin/restaurants/{restaurant_id}")
async def delete_restaurant_admin(restaurant_id: str, admin=Depends(get_current_admin)):
    # Delete all foods from this restaurant
    await db.foods.delete_many({"restaurant_id": restaurant_id})
    await db.restaurants.delete_one({"_id": ObjectId(restaurant_id)})
    return {"message": "Restaurant deleted"}

# Admin - Food Management
@app.get("/api/admin/foods")
async def get_all_foods_admin(admin=Depends(get_current_admin)):
    foods = await db.foods.find().to_list(length=1000)
    result = []
    for f in foods:
        result.append({
            "id": str(f["_id"]),
            "name": f.get("name", ""),
            "restaurant_id": f.get("restaurant_id", ""),
            "restaurant_name": f.get("restaurant_name", ""),
            "price": f.get("price", 0),
            "image": f.get("image", ""),
            "category": f.get("category", ""),
            "rating": f.get("rating", 0),
            "is_available": f.get("is_available", True)
        })
    return {"foods": result}

@app.post("/api/admin/foods")
async def create_food_admin(food: FoodCreate, admin=Depends(get_current_admin)):
    food_dict = food.dict()
    food_dict["created_at"] = datetime.utcnow()
    result = await db.foods.insert_one(food_dict)
    return {"message": "Food created", "id": str(result.inserted_id)}

@app.put("/api/admin/foods/{food_id}")
async def update_food_admin(food_id: str, update: FoodUpdate, admin=Depends(get_current_admin)):
    update_dict = {k: v for k, v in update.dict().items() if v is not None}
    if update_dict:
        await db.foods.update_one({"_id": ObjectId(food_id)}, {"$set": update_dict})
    return {"message": "Food updated"}

@app.delete("/api/admin/foods/{food_id}")
async def delete_food_admin(food_id: str, admin=Depends(get_current_admin)):
    await db.foods.delete_one({"_id": ObjectId(food_id)})
    return {"message": "Food deleted"}

# Admin - Order Management
@app.get("/api/admin/orders")
async def get_all_orders_admin(admin=Depends(get_current_admin)):
    orders = await db.orders.find().sort("created_at", -1).to_list(length=1000)
    result = []
    for o in orders:
        user = await db.users.find_one({"_id": ObjectId(o["user_id"])})
        result.append({
            "id": str(o["_id"]),
            "user_name": user.get("name", "Unknown") if user else "Unknown",
            "user_email": user.get("email", "Unknown") if user else "Unknown",
            "total_price": o.get("total_price", 0),
            "status": o.get("status", "pending"),
            "items_count": len(o.get("items", [])),
            "created_at": o.get("created_at")
        })
    return {"orders": result}

@app.put("/api/admin/orders/{order_id}/status")
async def update_order_status_admin(order_id: str, status: str, admin=Depends(get_current_admin)):
    await db.orders.update_one({"_id": ObjectId(order_id)}, {"$set": {"status": status}})
    return {"message": f"Order status updated to {status}"}

# ============ RESTAURANT ENDPOINTS ============
@app.post("/api/restaurant/register")
async def register_restaurant(restaurant: RestaurantCreate):
    existing = await db.restaurants.find_one({"email": restaurant.email})
    if existing:
        raise HTTPException(400, "Email already registered")
    
    restaurant_dict = restaurant.dict()
    restaurant_dict["password"] = get_password_hash(restaurant.password)
    restaurant_dict["role"] = "restaurant"
    restaurant_dict["created_at"] = datetime.utcnow()
    restaurant_dict["orders_completed"] = 0
    restaurant_dict["total_revenue"] = 0
    
    result = await db.restaurants.insert_one(restaurant_dict)
    token = create_token({"sub": str(result.inserted_id)})
    
    return {
        "access_token": token,
        "token_type": "bearer",
        "restaurant_id": str(result.inserted_id),
        "restaurant_name": restaurant.name
    }

@app.post("/api/restaurant/login")
async def login_restaurant(login: RestaurantLogin):
    restaurant = await db.restaurants.find_one({"email": login.email})
    if not restaurant or not verify_password(login.password, restaurant["password"]):
        raise HTTPException(401, "Invalid credentials")
    
    token = create_token({"sub": str(restaurant["_id"])})
    return {
        "access_token": token,
        "token_type": "bearer",
        "restaurant_id": str(restaurant["_id"]),
        "restaurant_name": restaurant["name"]
    }

@app.get("/api/restaurant/profile")
async def get_restaurant_profile(restaurant=Depends(get_current_restaurant)):
    return {
        "id": str(restaurant["_id"]),
        "name": restaurant["name"],
        "email": restaurant["email"],
        "phone": restaurant.get("phone", ""),
        "location": restaurant.get("location", ""),
        "cuisine": restaurant.get("cuisine", ""),
        "description": restaurant.get("description", ""),
        "image": restaurant.get("image", ""),
        "opening_time": restaurant.get("opening_time", ""),
        "closing_time": restaurant.get("closing_time", ""),
        "orders_completed": restaurant.get("orders_completed", 0),
        "total_revenue": restaurant.get("total_revenue", 0)
    }

# Restaurant - Food Management
@app.get("/api/restaurant/foods")
async def get_restaurant_foods(restaurant=Depends(get_current_restaurant)):
    foods = await db.foods.find({"restaurant_id": str(restaurant["_id"])}).to_list(length=200)
    result = []
    for f in foods:
        result.append({
            "id": str(f["_id"]),
            "name": f.get("name", ""),
            "price": f.get("price", 0),
            "image": f.get("image", ""),
            "category": f.get("category", ""),
            "rating": f.get("rating", 0),
            "is_available": f.get("is_available", True),
            "description": f.get("description", "")
        })
    return {"foods": result}

@app.post("/api/restaurant/foods")
async def create_restaurant_food(food: FoodCreate, restaurant=Depends(get_current_restaurant)):
    food_dict = food.dict()
    food_dict["restaurant_id"] = str(restaurant["_id"])
    food_dict["restaurant_name"] = restaurant["name"]
    food_dict["created_at"] = datetime.utcnow()
    result = await db.foods.insert_one(food_dict)
    return {"message": "Food created", "id": str(result.inserted_id)}

@app.put("/api/restaurant/foods/{food_id}")
async def update_restaurant_food(food_id: str, update: FoodUpdate, restaurant=Depends(get_current_restaurant)):
    update_dict = {k: v for k, v in update.dict().items() if v is not None}
    if update_dict:
        await db.foods.update_one(
            {"_id": ObjectId(food_id), "restaurant_id": str(restaurant["_id"])},
            {"$set": update_dict}
        )
    return {"message": "Food updated"}

@app.delete("/api/restaurant/foods/{food_id}")
async def delete_restaurant_food(food_id: str, restaurant=Depends(get_current_restaurant)):
    await db.foods.delete_one({"_id": ObjectId(food_id), "restaurant_id": str(restaurant["_id"])})
    return {"message": "Food deleted"}

@app.patch("/api/restaurant/foods/{food_id}/availability")
async def toggle_food_availability(food_id: str, is_available: bool, restaurant=Depends(get_current_restaurant)):
    await db.foods.update_one(
        {"_id": ObjectId(food_id), "restaurant_id": str(restaurant["_id"])},
        {"$set": {"is_available": is_available}}
    )
    status = "available" if is_available else "sold out"
    return {"message": f"Food marked as {status}"}

# Restaurant - Order Management
@app.get("/api/restaurant/orders")
async def get_restaurant_orders(restaurant=Depends(get_current_restaurant)):
    restaurant_id = str(restaurant["_id"])
    restaurant_name = restaurant["name"]
    
    all_orders = await db.orders.find().sort("created_at", -1).to_list(length=500)
    
    restaurant_orders = []
    for order in all_orders:
        restaurant_items = []
        for item in order.get("items", []):
            if item.get("restaurant_id") == restaurant_id or item.get("restaurant_name") == restaurant_name:
                restaurant_items.append(item)
        
        if restaurant_items:
            user = await db.users.find_one({"_id": ObjectId(order["user_id"])})
            
            restaurant_orders.append({
                "id": str(order["_id"]),
                "user_name": user.get("name", "Unknown") if user else "Unknown",
                "user_email": user.get("email", "Unknown") if user else "Unknown",
                "user_phone": user.get("phone", "Not provided") if user else "Not provided",
                "delivery_address": order.get("address", {}),
                "items": restaurant_items,
                "total_amount": sum(item.get("price", 0) * item.get("quantity", 1) for item in restaurant_items),
                "total_order_amount": order.get("total_price", 0),
                "status": order.get("status", "pending"),
                "created_at": order.get("created_at"),
                "order_date": order.get("created_at").strftime("%d/%m/%Y %H:%M") if order.get("created_at") else "Unknown"
            })
    
    return {"orders": restaurant_orders}

@app.put("/api/restaurant/orders/{order_id}/status")
async def update_restaurant_order_status(order_id: str, status: str, restaurant=Depends(get_current_restaurant)):
    valid_statuses = ["pending", "confirmed", "preparing", "out_for_delivery", "delivered", "cancelled"]
    if status not in valid_statuses:
        raise HTTPException(400, f"Invalid status")
    
    result = await db.orders.update_one(
        {"_id": ObjectId(order_id)},
        {"$set": {"status": status}}
    )
    
    if result.modified_count == 0:
        raise HTTPException(404, "Order not found")
    
    if status == "delivered":
        order = await db.orders.find_one({"_id": ObjectId(order_id)})
        restaurant_name = restaurant["name"]
        restaurant_revenue = 0
        for item in order.get("items", []):
            if item.get("restaurant_name") == restaurant_name:
                restaurant_revenue += item.get("price", 0) * item.get("quantity", 1)
        
        await db.restaurants.update_one(
            {"_id": restaurant["_id"]},
            {"$inc": {"orders_completed": 1, "total_revenue": restaurant_revenue}}
        )
    
    return {"message": f"Order status updated to {status}"}

@app.get("/api/restaurant/stats")
async def get_restaurant_stats(restaurant=Depends(get_current_restaurant)):
    orders_data = await get_restaurant_orders(restaurant)
    orders = orders_data["orders"]
    
    return {
        "restaurant_name": restaurant["name"],
        "total_orders": len(orders),
        "pending_orders": len([o for o in orders if o["status"] == "pending"]),
        "confirmed_orders": len([o for o in orders if o["status"] == "confirmed"]),
        "preparing_orders": len([o for o in orders if o["status"] == "preparing"]),
        "out_for_delivery": len([o for o in orders if o["status"] == "out_for_delivery"]),
        "delivered_orders": len([o for o in orders if o["status"] == "delivered"]),
        "cancelled_orders": len([o for o in orders if o["status"] == "cancelled"]),
        "orders_completed": restaurant.get("orders_completed", 0),
        "total_revenue": restaurant.get("total_revenue", 0)
    }

# ============ AI RECOMMENDATION ============
@app.get("/api/recommend")
async def recommend(budget: str = "medium", user=Depends(get_current_user)):
    meal_type = get_time_based_meal()
    foods = await db.foods.find({"meal_type": meal_type, "is_available": True}).to_list(length=100)
    scored = []
    for food in foods:
        score = food.get("rating", 0)
        if budget == food.get("price_range", "medium"):
            score += 2
        scored.append((score, food))
    scored.sort(reverse=True, key=lambda x: x[0])
    recs = []
    for score, food in scored[:8]:
        recs.append({
            "id": str(food["_id"]),
            "name": food["name"],
            "restaurant_id": food.get("restaurant_id"),
            "restaurant_name": food.get("restaurant_name"),
            "price": food["price"],
            "image": food["image"],
            "category": food["category"],
            "rating": food["rating"]
        })
    return {"recommendations": recs, "meal_time": meal_type}

@app.post("/api/chat/mood-recommend")
async def mood_recommend(request: ChatRequest, user=Depends(get_current_user)):
    try:
        mood = request.mood.lower()
        meal_time = request.time_of_day or get_time_based_meal()
        
        mood_messages = {
            "sad": {"msg": "🌸 Cheer up! Here are some sweet desserts:", "category": "Dessert", "emoji": "🍰"},
            "chatpata": {"msg": "🌶️ Spicy snacks for you:", "category": "Snacks", "emoji": "🌶️"},
            "tired": {"msg": "🥤 Refreshing drinks to boost energy:", "category": "Beverages", "emoji": "🥤"},
            "happy": {"msg": "🎉 Celebration specials:", "category": "Fast Food", "emoji": "🎉"},
            "energetic": {"msg": "⚡ Power-packed meals:", "category": "Lunch", "emoji": "⚡"},
            "normal": {"msg": "🍽️ Popular recommendations:", "category": "All", "emoji": "🍽️"}
        }
        
        mood_info = mood_messages.get(mood, mood_messages["normal"])
        category_filter = mood_info["category"]
        
        if category_filter != "All":
            foods = await db.foods.find({"category": category_filter, "is_available": True}).to_list(length=50)
        else:
            foods = await db.foods.find({"is_available": True}).to_list(length=50)
        
        foods.sort(key=lambda x: x.get("rating", 0), reverse=True)
        
        recommendations = []
        for food in foods[:8]:
            recommendations.append({
                "id": str(food["_id"]),
                "name": food["name"],
                "restaurant_id": food.get("restaurant_id"),
                "restaurant_name": food.get("restaurant_name"),
                "price": food["price"],
                "image": food["image"],
                "category": food["category"],
                "rating": food["rating"],
                "why_recommended": f"Perfect for your {mood} mood! {mood_info['emoji']}"
            })
        
        return {
            "message": mood_info["msg"],
            "recommendations": recommendations,
            "mood": mood,
            "time_of_day": meal_time
        }
    except Exception as e:
        print(f"Chat error: {e}")
        raise HTTPException(500, f"Error: {str(e)}")

@app.get("/")
async def root():
    return {"message": "Food Ordering API", "status": "running", "currency": "INR"}

@app.get("/health")
async def health():
    return {"status": "healthy"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)