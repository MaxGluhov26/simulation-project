"""Model parameters for the Queuechella festival simulation.

All times are in minutes. The festival runs for two days, 09:00-20:00 each day,
on one continuous clock:

    day 1: [0, 660)        day 2: [660, 1320)
"""

# --------------------------------------------------------------------------- #
# Clock
# --------------------------------------------------------------------------- #
MIN_PER_HOUR = 60
DAY_LEN = 660                        # 09:00 -> 20:00 = 11 hours

# Within-day landmarks (minutes since that day's 09:00)
OPEN = 0                             # 09:00
TEN_AM = 1 * MIN_PER_HOUR            # 10:00
ONE_PM = 4 * MIN_PER_HOUR            # 13:00
THREE_PM = 6 * MIN_PER_HOUR          # 15:00
FOUR_PM = 7 * MIN_PER_HOUR           # 16:00
CLOSE = DAY_LEN                      # 20:00

# Absolute (two-day) landmarks
DAY1_OPEN = 0
DAY1_CLOSE = DAY_LEN
DAY2_OPEN = DAY_LEN
DAY2_CLOSE = 2 * DAY_LEN
FESTIVAL_CLOSE = DAY2_CLOSE

LUNCH_START = ONE_PM                 # lunch window 13:00-15:00 every day
LUNCH_PROB = 0.70                    # share of visitors who eat lunch (per day)
DISLIKE_DISH_PROB = 0.40
DISLIKE_DISH_PENALTY = 0.6
LUNCH_END = THREE_PM

# --------------------------------------------------------------------------- #
# Satisfaction scale: everyone starts neutral at 5, always clamped to [0, 10]
# --------------------------------------------------------------------------- #
SATISFACTION_INIT = 5.0
SATISFACTION_MIN = 0.0
SATISFACTION_MAX = 10.0

# --------------------------------------------------------------------------- #
# Capacities and servers
# --------------------------------------------------------------------------- #
ENTRANCE_CLERKS = 5
MAINSTAGE_CAPACITY = 200
SIDESTAGE_CAPACITY = 100
DJSTAGE_CAPACITY = 70
PHOTO_STATIONS = 3
CHARGING_SLOTS = 150
MERCH_REGISTERS = 7
BODYART_ARTISTS = 2

MAINSTAGE_BREAK = 10                 # minutes between consecutive shows
SIDESTAGE_BREAK = 5

# MainStage: the 10 furthest-seated groups may walk out 15 min into a show
MAINSTAGE_FAR_COUNT = 10
MAINSTAGE_FAR_LEAVE_AFTER = 15
MAINSTAGE_FAR_LEAVE_PROB = 0.5

# BodyArt: each artist takes a 15-minute break after every 10 designs
BODYART_BREAK_EVERY = 10
BODYART_BREAK_LEN = 15

# --------------------------------------------------------------------------- #
# Prices (NIS)
# --------------------------------------------------------------------------- #
PRICE_ENTRANCE = 500                 # ticket only
PRICE_LODGING_ADDON = 250            # lodging bought later (couples decide at day end)
PRICE_ENTRANCE_WITH_LODGING = 700    # bundle bought at the gate (friend groups who plan to stay)
PRICE_PHOTO_PRINT = 30

# Merch basket: item -> (purchase probability, price)
MERCH_ITEMS = {
    "festival_shirt": (0.8, 100),
    "festival_cap": (0.4, 50),
    "flag": (0.9, 40),
    "band_shirt": (0.3, 200),        # probability is scenario-dependent
}

BURGER, PIZZA, ASIAN = "BURGER", "PIZZA", "ASIAN"
FOOD_PRICE_BURGER = 100
FOOD_PRICE_PIZZA_PERSONAL = 40
FOOD_PRICE_PIZZA_FAMILY = 100        # family tray, feeds three
FOOD_PRICE_ASIAN = 65

# --------------------------------------------------------------------------- #
# Genres, venue names
# --------------------------------------------------------------------------- #
MAINSTREAM, INDIE, ELECTRONIC = "MAINSTREAM", "INDIE", "ELECTRONIC"
GENRE_WEIGHT = {MAINSTREAM: 3, INDIE: 2, ELECTRONIC: 1}   # weight G in the satisfaction formula

CAT_PERFORMANCE = "performance"
CAT_STATION = "station"

PHOTO = "PhotoStation"
CHARGING = "ChargingStation"
MERCH = "MerchTent"
BODYART = "BodyArt"
MAINSTAGE = "MainStage"
SIDESTAGE = "SideStage"
DJSTAGE = "DJStage"

# --------------------------------------------------------------------------- #
# Input distributions
# --------------------------------------------------------------------------- #
# Fitted to samples_for_simulation.xlsx (notebook section 2):
FRIENDS_ARRIVAL_RATE = 0.7293        # Exponential, groups per minute (MLE = 1 / sample mean)
MAINSTAGE_GUMBEL_LOC = 50.1309       # Gumbel-min (left-skewed), minutes; mean ~45.6
MAINSTAGE_GUMBEL_SCALE = 7.8635

# Given by the brief:
COUPLE_ARRIVAL_RATE = 60.0 / 60.0    # 60 couples per hour -> 1 per minute
# 500 singles per day, arriving only between 09:00 and 16:00 (420 minutes).
SINGLE_ARRIVAL_RATE = 500.0 / (FOUR_PM - OPEN)
