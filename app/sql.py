from ast import match_case
from os import WCOREDUMP, wait
from typing import Any
import psycopg2
from psycopg2 import sql
from psycopg2.extras import RealDictCursor
import variables as var


run_id =None

def create_db():
    connection1 = psycopg2.connect(
            dbname = var.DBname,
            user = var.rootUser,
            password = var.rootPass,
            host = var.sqlHost,
            port = var.sqlPort,
            )
    connection1.autocommit = True
    cur = connection1.cursor()

    # check if db exists
    cur.execute("SELECT 1 FROM pg_database WHERE datname=%s", (var.mainDBname,))
    exists = cur.fetchone()

    if not exists:
        cur.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(var.mainDBname)))
        print (f"Created Database '{var.mainDBname}'")
    else :
        print (f"Database '{var.mainDBname}' Already Exists, Continuing")

    # Creates user for db
    cur.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (var.user,))
    existingUser = cur.fetchone()
    if not existingUser:
        cur.execute(sql.SQL("CREATE USER {} WITH PASSWORD %s").format(sql.Identifier(var.user)), [var.password])
        print (f"User '{var.user}' created")
    else:
        print (f"User '{var.user}' already exists")

    # Grant permission of db to user
    cur.execute(sql.SQL("GRANT ALL PRIVILEGES ON DATABASE {} TO {}").format(sql.Identifier(var.mainDBname), sql.Identifier(var.user)))
    print (f"Privileges granted to '{var.user}' on '{var.mainDBname}'")

    cur.close()
    connection1.close()

def init_tables(conn:psycopg2.extensions.connection):
    global run_id
    cur = conn.cursor()
    status_table = """
        CREATE TABLE IF NOT EXISTS Status(
            id SERIAL PRIMARY KEY,
            time TIMESTAMP NOT NULL DEFAULT NOW(),

            --global dns status
            global_dns_up boolean,
            global_dns_ip TEXT,
            global_dns_id INTEGER REFERENCES DNS_Results(id) ON DELETE CASCADE,
            
            --global status
            global_internet_up boolean,
            global_speed text,
            global_latency double precision,
            global_reliability double precision,
            global_stability double precision,
            global_ping_id INTEGER REFERENCES ping_results(id) ON DELETE CASCADE,

            --local dns status
            local_dns_up boolean,
            local_dns_ip TEXT,
            local_dns_id INTEGER REFERENCES DNS_Results(id) ON DELETE CASCADE,

            --local status
            local_network_up boolean,
            local_speed text,
            local_latency double precision,
            local_reliability double precision,
            local_stability double precision,
            local_ping_id INTEGER REFERENCES ping_results(id) ON DELETE CASCADE,

            run_id INTEGER REFERENCES running_status(id) ON DELETE CASCADE

        );
    """

    dns_results = """
        CREATE TABLE IF NOT EXISTS DNS_Results(
            id SERIAL PRIMARY KEY,
            time TIMESTAMP NOT NULL DEFAULT NOW(),
            
            dns_type text,
            
            domain text,
            dns_server text,
            success boolean,
            error_reason text,
            resolved_IP TEXT[],

            run_id INTEGER REFERENCES running_status(id) ON DELETE CASCADE

        );
    """

    ping_results = """
        CREATE TABLE IF NOT EXISTS ping_results(
            id SERIAL PRIMARY KEY,
            time TIMESTAMP NOT NULL DEFAULT NOW(),
            --type: global, local
            ping_type text,
            --results
            ip text,
            icmp_seq integer,
            ttl integer,
            time_ms double precision,
            packets_transmitted INTEGER,
            packets_recieved INTEGER,
            packet_loss_percent INTEGER,
            rtt_min double precision,
            rtt_avg double precision,
            rtt_max DOUBLE PRECISION,
            rtt_mdev DOUBLE PRECISION,
            success BOOLEAN,

            run_id INTEGER REFERENCES running_status(id) ON DELETE CASCADE
        );

    """

    route_results = ("""
        CREATE TABLE IF NOT EXISTS route_summary(
            id SERIAL PRIMARY KEY,
            time TIMESTAMP NOT NULL DEFAULT NOW(),

            hop_count INTEGER,
            host text,
            packet_loss_total double precision,

            latency_avg double precision,
            latency_min double precision,
            latency_max double precision,

            stdev_avg double precision,

            success_status boolean,
            error_message TEXT,

            run_id integer references running_status(id) on delete cascade
        );

        CREATE TABLE IF NOT EXISTS route_hops (
            id serial primary key,
            time timestamp not null default NOW(),

            hop_num integer,
            hop_id integer references route_summary(id) on delete cascade,
            host TEXT,
            ip_queried TEXT,
            
            loss_percent double precision,
            packets_sent integer,
            
            avg_latency double precision,
            last_latency double precision,
            best_latency double precision,
            worst_latency double precision,
            stdev double precision,

            run_id integer references running_status(id) on delete cascade

        )
    """)

    curl_results = ("""
        CREATE TABLE IF NOT EXISTS http_test_result (
            id serial primary key,
            time timestamp not null default NOW(),

            http_version TEXT,
            status_code integer,
            status_text TEXT,
            location TEXT,
            content_type text,
            charset text,

            server text,
            content_length integer,
            success_status boolean ,
            run_id integer references running_status(id) on delete cascade

        )
    """)


    tcp_results = ("""
        CREATE TABLE IF NOT EXISTS tcp_test_result (
            id serial primary key,
            time timestamp not null default NOW(),

            host text,
            ip text,
            port integer,

            protocol text,
            success_status boolean,
            status_text text,

            run_id integer references running_status(id) on delete cascade
        )
    """)


    running_status = """
        CREATE TABLE IF NOT EXISTS running_status(
           id SERIAL PRIMARY KEY,
           start_time TIMESTAMP NOT NULL DEFAULT NOW(),
           end_time TIMESTAMP,
           device text,
           status TEXT NOT NULL DEFAULT 'running'
        );
    """

    cur.execute(running_status)

    cur.execute(dns_results)
    cur.execute(ping_results)
    cur.execute(route_results)
    cur.execute(curl_results)
    cur.execute(tcp_results)

    cur.execute(status_table)
    print ("Tables Created or Already Exists")
    # update running status
    cur.execute("""
        UPDATE running_status
        SET end_time=COALESCE(end_time, NOW()), status = 'stopped' 
        WHERE status = 'running'
                """)

    cur.execute("""
        INSERT INTO running_status (start_time,device, status) VALUES (NOW(), %s, 'running')
        RETURNING id
                """, (var.device_name,))
    run_id = cur.fetchone()
    print("Started session")


    cur.close()
    conn.commit()


def update_status(conn:psycopg2.extensions.connection):
    cur = conn.cursor()
    cur.execute("""
        UPDATE running_status 
        SET end_time = NOW() 
        WHERE id = %s
                """, (run_id,))

    cur.close()
    conn.commit()


def exit_status(conn:psycopg2.extensions.connection):
    cur = conn.cursor()
    cur.execute("""
        UPDATE running_status 
        SET end_time = NOW(), status='stopped' 
        WHERE id = %s
                """, (run_id,))

    print("Stoping Session " + str(run_id))
    cur.close()
    conn.commit()

def get_run_id(conn:psycopg2.extensions.connection):
    global run_id
    cur = conn.cursor()
    cur.execute("SELECT s.id FROM running_status s WHERE s.status='running'")
    run_id = cur.fetchone()


def insert_ping(conn:psycopg2.extensions.connection, ping_dict:dict[str, Any], ping_type:str = "global"):
    cur = conn.cursor()
    global run_id
    ping_dict.update ({
            "ping_type" : ping_type, 
            "run_id" :run_id
        })

    cur.execute("""
        INSERT INTO ping_results (ping_type, ip, icmp_seq, ttl, time_ms, packets_transmitted, packets_recieved, packet_loss_percent, rtt_min, rtt_avg, rtt_max, rtt_mdev, success, run_id) 
        VALUES
        (
            %(ping_type)s, 
            %(ip)s, 
            %(icmp_seq)s, 
            %(ttl)s, 
            %(time_ms)s, 
            %(packets_transmitted)s, 
            %(packets_received)s, 
            %(packet_loss_percent)s, 
            %(rtt_min)s, 
            %(rtt_avg)s, 
            %(rtt_max)s, 
            %(rtt_mdev)s, 
            %(success)s, 
            %(run_id)s 

        )
        RETURNING id
    """, ping_dict)

    pingID = cur.fetchone()

    cur.close()
    conn.commit()

    return pingID


def insert_dns(conn:psycopg2.extensions.connection, dns_dict:dict[str, Any], dns_type:str = "global"):
    cur = conn.cursor()
    global run_id
    dns_dict.update({
        "dns_type":dns_type,
        "run_id": run_id
        })
    cur.execute("""
        INSERT INTO dns_results(dns_type, domain, dns_server, success, error_reason, resolved_IP, run_id)
        VALUES (
            %(dns_type)s,
            %(query)s,
            %(server)s,
            %(success)s,
            %(error_reason)s,
            %(addresses)s,
            %(run_id)s
        )
        RETURNING id
            """, dns_dict)

    dnsID = cur.fetchone()

    cur.close()
    conn.commit()

    return dnsID


def insert_tcp(conn:psycopg2.extensions.connection, tcp_dict:dict [str, Any]):
    cur = conn.cursor()
    global run_id
    tcp_dict.update({"run_id":run_id})
    cur.execute("""
        INSERT INTO tcp_test_result (host, ip, port, protocol, success_status, status_text, run_id)
        values (
            %(host)s,
            %(ip)s,
            %(port)s,
            %(protocol)s,
            %(success)s,
            %(status_text)s,
            %(run_id)s
        )
        RETURNING id
                """, tcp_dict)
    tcpID = cur.fetchone()
    cur.close()
    conn.commit()

    return tcpID

def insert_http(conn:psycopg2.extensions.connection, http_dict: dict[str, Any]):
    cur = conn.cursor()
    global run_id
    http_dict.update ({"run_id": run_id})
    cur.execute("""
        INSERT INTO http_test_result (http_version, status_code, status_text, location, content_type, charset, server, content_length, success_status, run_id) 
        VALUES (
            %(HTTP Version)s,
            %(Status Code)s,
            %(Status Text)s,
            %(Location)s,
            %(Content-Type)s,
            %(Charset)s,
            %(Server)s,
            %(Content-Length)s,
            %(success)s,
            %(run_id)s
        )
        RETURNING id
    """, http_dict)

    httpID = cur.fetchone()
    cur.close()
    conn.commit()

    return httpID


def insert_route(conn:psycopg2.extensions.connection, summary_dict:dict[str, Any], hops_arr:list[dict[str,Any]]):
    cur = conn.cursor()
    global run_id
    summary_dict.update({"run_id": run_id})
    # Insert into route_summary
    cur.execute("""
        INSERT INTO route_summary (time, hop_count, host, packet_loss_total, latency_avg, latency_min, latency_max, stdev_avg, success_status, error_message, run_id)
        VALUES (
            %(timestamp)s :: TIMESTAMP,
            %(hop_count)s,
            %(target_host)s,
            %(packet_loss_total)s,
            %(ping_avg)s,
            %(ping_min)s,
            %(ping_max)s,
            %(ping_stdev)s,
            %(success)s,
            %(error)s,
            %(run_id)s
            )
        

        RETURNING id
    """, summary_dict)
    summaryID = cur.fetchone()

    # Insert into route_hops
    hopsID = []
    if len(hops_arr) >0:
        for d in hops_arr:
            d.update({"run_id": run_id, "hop_id":summaryID})
            cur.execute("""
                INSERT INTO route_hops (hop_num, hop_id, host, ip_queried, loss_percent, packets_sent, avg_latency, last_latency, best_latency, worst_latency, stdev, run_id)
                VALUES (
                    %(hop_num)s,
                    %(hop_id)s,
                    %(host)s,
                    %(ip)s,
                    %(loss_percent)s,
                    %(sent)s,
                    %(avg)s,
                    %(last)s,
                    %(best)s,
                    %(worst)s,
                    %(stdev)s,
                    %(run_id)s
                )            
                RETURNING id
            """, d)
            hopsID.append(cur.fetchone())
    cur.close()
    conn.commit()
    return summaryID, hopsID







def cal_speed(latency:float, up:bool = True):
    if up:
        if latency<var.fast:
            return "Fast"
        elif latency>var.slow:
            return "Slow"
        else:
            return "Medium"
    else:
        return "DOWN"



def add_status(conn:psycopg2.extensions.connection, ids:dict[str,Any]):
    global run_id
    cur = conn.cursor()
    global_dns=local_dns= {
            "dns_up": False,
            "dns_ip": None,
            "dns_id":None
            }
    global_ping=local_ping={
            "network_up": False,
            'speed':None,
            'latency':None,
            'reliability':None,
            'stability':None,
            'ping_id':None
            }
    #get data from server
    #dns
    with conn.cursor(cursor_factory=RealDictCursor) as cur:
        cur.execute("""
            SELECT d.success, d.dns_server, d.id, d.dns_type FROM dns_results d WHERE id = %s OR id = %s
            """, (ids.get("global_dns"),(ids.get("local_dns"),)))
        dns_result = cur.fetchall()
         #ping
        cur.execute("""
            SELECT p.success, p.time_ms, p.packet_loss_percent, p.rtt_mdev, p.id, p.ping_type FROM ping_results p WHERE id = %s OR id = %s
            """, (ids.get("global_ping"),(ids.get("local_ping"),)))

        ping_result = cur.fetchall()

        # Update DNS
        for x in dns_result:
            target = local_dns if x.get("dns_type") == "local" else global_dns
            target ={
                "dns_up": x.get("success"),
                "dns_ip": x.get("dns_server"),
                "dns_id": x.get("id")
            }
            if x.get("dns_type") == "local":
                local_dns =(target)
            else :
                global_dns =(target)


        # Update Ping
        for x in ping_result:
            packet_loss = x.get("packet_loss_percent", 0) if x.get("packet_loss_percent", 0) is not None else 0
            target = local_ping if x.get("ping_type") == "local" else global_ping
            target = {
                "network_up": x.get("success"),
                "speed": cal_speed(x.get("time_ms"), x.get("success")),
                "latency": x.get("time_ms"),
                "reliability": 100 - packet_loss,
                "stability": x.get("rtt_mdev"),
                "ping_id": x.get("id")
            }
            if x.get("ping_type") == "local":
                local_ping =(target)
            else :
                global_ping =(target)




        # Merge everything for the insert
        insert_data = {
            "global_dns_up": global_dns["dns_up"],
            "global_dns_ip": global_dns["dns_ip"],
            "global_dns_id": global_dns["dns_id"],
            "global_internet_up": global_ping["network_up"],
            "global_speed": global_ping["speed"],
            "global_latency": global_ping["latency"],
            "global_reliability": global_ping["reliability"],
            "global_stability": global_ping["stability"],
            "global_ping_id": global_ping["ping_id"],

            "local_dns_up": local_dns["dns_up"],
            "local_dns_ip": local_dns["dns_ip"],
            "local_dns_id": local_dns["dns_id"],
            "local_network_up": local_ping["network_up"],
            "local_speed": local_ping["speed"],
            "local_latency": local_ping["latency"],
            "local_reliability": local_ping["reliability"],
            "local_stability": local_ping["stability"],
            "local_ping_id": local_ping["ping_id"],

            "run_id": run_id
        }

        # Build dynamic insert
        columns = ", ".join(insert_data.keys())
        placeholders = ", ".join([f"%({k})s" for k in insert_data.keys()])
        query = f"INSERT INTO status ({columns}) VALUES ({placeholders}) RETURNING id"

        cur.execute(query, insert_data)
        new_id = cur.fetchone()["id"]

        conn.commit()
        return new_id



if __name__ == "__main__":
    create_db()
