from datetime import timedelta

DOMAIN = "aux_home"
CONF_COUNTRY = "country"
DEFAULT_COUNTRY = "BEL"
AUX_HOST = "https://eu-smthome-api.aux-global.com"
AUX_USER_AGENT = "AUXAC/2.3.2 (iPhone; iOS 18.6.2; Scale/3.00)"
STATIC_APP_TOKEN = "MDczZTVlYzk2NTJjNGM2N2JjOWE1ZmI0YWU2NGRhMzZAZGUyMTRjNDZmOGY2NGZjMmEzNjQ1ODM5YmI1OTQyZjU="
ACCOUNT_AES_KEY = b"4083aux63e3444a2"
UPDATE_INTERVAL = timedelta(seconds=60)

HVAC_TO_AUX = {
    "auto": 0,
    "cool": 1,
    "dry": 2,
    "heat": 4,
    "fan_only": 6,
}
AUX_TO_HVAC = {value: key for key, value in HVAC_TO_AUX.items()}

FAN_TO_AUX = {
    "low": 0,
    "medium": 1,
    "high": 2,
    "mute": 3,
    "auto": 4,
    "turbo": 5,
    "medium_low": 6,
    "medium_high": 7,
}
AUX_TO_FAN = {value: key for key, value in FAN_TO_AUX.items()}

# status.control uses the legacy Broadlink wire encoding, not the wind_speed
# values accepted by the control endpoint.
WIRE_FAN_TO_HA = {
    1: "high",
    2: "medium",
    3: "low",
    4: "turbo",
    5: "auto",
}
