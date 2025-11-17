import os
import platform
import network as net

# --- SQL Variables ---
sqlHost = os.getenv("SQL_HOST", "localhost")
sqlPort = int(os.getenv("SQL_PORT", "5432"))

# --- Root Database Credentials ---
DBname = os.getenv("ROOT_DB_NAME", "postsql")
rootUser = os.getenv("ROOT_USER", "root")
rootPass = os.getenv("ROOT_PASS", "root")

# --- Application Database Credentials ---
mainDBname = os.getenv("DB_NAME","network_monitor_test")
user = os.getenv("DB_USER", "network")
password = os.getenv("DB_PASSWORD", "network")

# --- Test Variables ---
global_ip = os.getenv("GLOBAL_PING", "8.8.8.8")
local_ip = os.getenv("LOCAL_PING", None)
dns_domain = os.getenv("DNS_DOMAIN", "google.com")
local_domain = os.getenv("LOCAL_DOMAIN", "localhost")


# --- DNS Servers ---
local_dns = os.getenv("LOCAL_DNS", None)  # None for default
global_dns = os.getenv("GLOBAL_DNS", "9.9.9.9")  # Public DNS

# --- Speed parameters ---
fast = int(os.getenv("FAST_SPEED", 10))
slow = int(os.getenv("SLOW_SPEED", 100))

# --- Timing ---
running_delay = int(os.getenv("RUNNING_DELAY", 30))  # seconds between runs

delay = int(os.getenv("DB_RETRY_DELAY", 10))         # DB retry delay
max_retries = int(os.getenv("DB_MAX_RETRIES", 60))   # DB max retries

# --- Refresh dynamic variables ---
def refresh():
    global local_ip
    if local_ip is None:
        # Only compute default gateway if not overridden
        local_ip = net.get_default_gateway()

refresh()


device_name = os.getenv("DEVICE_NAME", platform.node())






