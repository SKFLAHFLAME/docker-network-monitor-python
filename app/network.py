import subprocess 
import platform
import re
import netifaces
from http import HTTPStatus
import datetime
import statistics

def ping(host):
    if platform.system().lower() == "windows":
        command = ["ping", "-W", "1", "-n", "2", host]
    else:
        command = ["ping", "-W", "1", "-c", "2", host]


    result = subprocess.run(command, capture_output=True)

    output = result.stdout.decode()

    data = {}

    # Always try to parse the IP from header
    m = re.search(r"PING .* \((.*?)\)", output)
    if m:
        data["ip"] = m.group(1)
    else:
        data["ip"] = None

    # Try to parse reply line (may not exist)
    m = re.search(r"icmp_seq=(\d+) ttl=(\d+) time=([\d.]+)", output)
    if m:
        data["icmp_seq"] = int(m.group(1))
        data["ttl"] = int(m.group(2))
        data["time_ms"] = float(m.group(3))
    else:
        data["icmp_seq"] = None
        data["ttl"] = None
        data["time_ms"] = None

    # Packet statistics (always present)
    m = re.search(r"(\d+) packets transmitted, (\d+) received, (\d+)% packet loss", output)
    if m:
        data["packets_transmitted"] = int(m.group(1))
        data["packets_received"] = int(m.group(2))
        data["packet_loss_percent"] = int(m.group(3))
    else:
        data["packets_transmitted"] = None
        data["packets_received"] = None
        data["packet_loss_percent"] = None


    # RTT stats appear only if at least one packet returned
    m = re.search(r"rtt .* = ([\d.]+)/([\d.]+)/([\d.]+)/([\d.]+)", output)
    if m:
        data["rtt_min"] = float(m.group(1))
        data["rtt_avg"] = float(m.group(2))
        data["rtt_max"] = float(m.group(3))
        data["rtt_mdev"] = float(m.group(4))
    else:
        data["rtt_min"] = None
        data["rtt_avg"] = None
        data["rtt_max"] = None
        data["rtt_mdev"] = None


    if result.returncode==0:
        data["success"] = True
    else:
        data["success"]=False

    return data
     
def nslookup(host, server=None):
    if server is not None:
        command = ["nslookup", host, server]
    else:
        command = ["nslookup", host]
    result = subprocess.run(command, capture_output=True)
    output = result.stdout.decode()


    data = {
        "query": host,
        "success": False,
        "addresses": [],
        "server": None,
        "error": False,           # True if lookup failed
        "error_reason": None      # Reason string, e.g., NXDOMAIN
    }

    # Extract DNS server
    m = re.search(r"Server:\s*(.*)", output)
    if m:
        data["server"] = m.group(1).strip()

    # Check for errors
    if "NXDOMAIN" in output:
        data["error"] = True
        data["error_reason"] = "NXDOMAIN"
    elif "SERVFAIL" in output:
        data["error"] = True
        data["error_reason"] = "SERVFAIL"
    elif "REFUSED" in output:
        data["error"] = True
        data["error_reason"] = "REFUSED"
    elif result.returncode != 0:
        data["error"] = True
        data["error_reason"] = "Unknown error"

    # If no errors, parse addresses
    if not data["error"]:
        data["success"] = True
        addresses = re.findall(r"Address:\s*([0-9a-fA-F.:]+)", output)
        # Skip server IP if first address matches server
        if data["server"] and addresses and addresses[0] == data["server"]:
            addresses = addresses[1:]
        data["addresses"] = addresses

    return data


def curl(host):
    command = ["curl", "-I", host]
    result = subprocess.run(command, capture_output=True)

    # Decode and split headers
    headers = result.stdout.decode().strip().split("\r\n")
    status_line = headers[0]
    header_dict = dict(line.split(": ", 1) for line in headers[1:] if ": " in line)

    # Parse status line
    parts = status_line.split(" ", 2)
    if len(parts)>1:
        http_version = parts[0]
        status_code = parts[1]
        status_text = parts[2] if len(parts) > 2 else HTTPStatus(int(status_code)).phrase
    else :
        http_version =status_code= None
        status_text = "No Connection"

    # Extract essential fields
    parsed = {
        "HTTP Version": http_version,
        "Status Code": status_code,
        "Status Text": status_text,
        "Location": header_dict.get("Location", None),
        "Content-Type": header_dict.get("Content-Type", "").split(";")[0],
        "Charset": (re.search(r"charset=([\w-]+)", header_dict.get("Content-Type", "")) or [None, ""])[1],
        "Server": header_dict.get("Server", None),
        "Content-Length": header_dict.get("Content-Length", None),
        "success" : (result.returncode == 0)
        }

    return parsed


def tcp_test(host, port=80, timeout:int = 1):
    port = str(port)
    command = ["nc", "-zvw", str(timeout), host, port]
    result = subprocess.run(command, capture_output=True)

    text = (result.stdout.decode(errors="ignore") + result.stderr.decode(errors="ignore")).strip()


    result = {
        "host": host,
        "ip": None,
        "port": port,
        "protocol": None,
        "success": (result.returncode == 0),
        "status_text": ""
    }

    # Match host/ip/port/proto
    patterns = [
        r'Connection to (?P<host>[\w\.\-]+) \((?P<ip>[\d\.:a-fA-F]+)\) (?P<port>\d+) port \[(?P<proto>[^\]]+)\]',
        r'(?P<host>[\w\.\-]+) \[(?P<ip>[\d\.:a-fA-F]+)\] (?P<port>\d+) \((?P<proto>[^\)]+)\)',
        r'connect to (?P<host>[\w\.\-]+) port (?P<port>\d+) \((?P<proto>[^\)]+)\)'
    ]


    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            g = m.groupdict()
            result.update({
                "host": g.get("host"),
                "port": int(g["port"]) if g.get("port") else None,
                "ip": g.get("ip"),
                "protocol": g.get("proto")
            })
            break

    # fallback for IP
    if not result["ip"]:
        ip_match = re.search(r'\b\d{1,3}(?:\.\d{1,3}){3}\b', text)
        if ip_match:
            result["ip"] = ip_match.group(0)

    # status text
    if result["success"]:
        result["status_text"] = "Connection succeeded"
    else:
        reasons = {
            "Connection refused": "Port closed",
            "timed out": "Connection timed out",
            "Temporary failure in name resolution": "DNS resolution failed",
            "Name or service not known": "DNS resolution failed",
            "No route to host": "Host unreachable",
            "Network is unreachable": "Network unreachable",
            "Connection reset": "Connection reset",
            "Invalid argument": "Invalid parameters"
        }

        for key, val in reasons.items():
            if key.lower() in text.lower():
                result["status_text"] = val
                break

        if not result["status_text"]:
            result["status_text"] = "Unknown failure"

    return result


def route_track(host, pingNo:int = 3):
    command = ["mtr", "-rCc", str(pingNo), host]
    result=proc = subprocess.run (command, capture_output=True)

    output = result.stdout.decode()

    # Base structure
    summary = {
        "target_host": None,
        "timestamp": datetime.datetime.now().isoformat(sep=' ', timespec='seconds'),
        "hop_count": 0,
        "packet_loss_total": None,
        "avg_latency_total": None,
        "ping_min": None,
        "ping_max": None,
        "ping_avg": None,
        "ping_stdev": None,
        "success": False,
        "error": None,
    }
    hops = []

    # Handle failed run
    if proc.returncode != 0 or not proc.stdout:
        summary["success"] = False
        summary["error"] = proc.stderr.decode("utf-8", errors="ignore").strip()
        return summary, hops

    # Parse stdout (CSV-like)
    text = proc.stdout.decode("utf-8", errors="ignore").strip()
    lines = [line for line in text.split("\n") if line.strip()]
    if len(lines) < 2:
        summary["success"] = False
        summary["error"] = "No valid MTR output"
        return summary, hops

    header = lines[0].split(",")
    data_lines = lines[1:]

    # Extract per-hop info
    for line in data_lines:
        parts = line.split(",")
        if len(parts) < 14:
            continue  # skip malformed lines

        (
            mtr_ver, start_time, status, host, hop_num, ip, loss, snt, *_,
            last, avg, best, wrst, stdev
        ) = parts[:14]

        # Handle missing/unknown hops
        ip = ip if ip not in ("???", "") else None
        host = host if host not in ("???", "") else None

        hop = {
            "hop_num": int(hop_num) if hop_num.isdigit() else None,
            "host": host,
            "ip": ip,
            "loss_percent": float(loss) if loss.replace(".", "", 1).isdigit() else None,
            "sent": int(snt) if snt.isdigit() else None,
            "last": safe_float(last),
            "avg": safe_float(avg),
            "best": safe_float(best),
            "worst": safe_float(wrst),
            "stdev": safe_float(stdev),
        }
        hops.append(hop)

    if not hops:
        summary["success"] = False
        summary["error"] = "No hops parsed"
        return summary, hops

    # Compute summary stats
    summary["success"] = True
    summary["target_host"] = hops[-1]["host"] or "unknown"
    summary["hop_count"] = len(hops)

    valid_avg = [h["avg"] for h in hops if h["avg"] not in (None, 0.0)]
    if valid_avg:
        summary["avg_latency_total"] = valid_avg[-1]
        summary["ping_min"] = min(valid_avg)
        summary["ping_max"] = max(valid_avg)
        summary["ping_avg"] = statistics.mean(valid_avg)
        summary["ping_stdev"] = statistics.pstdev(valid_avg)

    # Total packet loss (to final hop)
    last_loss = hops[-1].get("loss_percent")
    summary["packet_loss_total"] = last_loss if last_loss is not None else 100.0

    return summary, hops


def safe_float(value):
    """Convert to float safely."""
    try:
        return float(value)
    except (ValueError, TypeError):
        return None
    



def get_default_gateway():
   gws = netifaces.gateways()
   default = gws.get("default", {})
   if netifaces.AF_INET in default:
       return default[netifaces.AF_INET][0]
   return "127.0.0.1"



if __name__=="__main__":
    s,h=route_track("8.8.8.8")
    print (s, "\n\n", h, "\n")

    print (nslookup("google.com"))
    print ()
    print (nslookup("123.local"))
    print ()
    print (nslookup("audiobookbay.lu"))
    print ()
    print (ping ("google.com"))
    print (ping ("2.3.4.5"))
    print (ping ("192.168.0.1"))


    print (curl("google.com"))
    print (curl("audiobookshelf.com"))
    print ()
    print (tcp_test("google.com", 80))
    print (tcp_test("u.com", 80))
    print (tcp_test("google.com", 81))
    

    print (get_default_gateway())
