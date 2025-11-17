import signal
import sys
import variables as var
import network as net
import sql
import psycopg2
import time


def init(): 
    sql.create_db()
    conn = psycopg2.connect(
                dbname = var.mainDBname,
                user = var.user,
                password = var.password,
                host = var.sqlHost,
                port = var.sqlPort
            )
    sql.init_tables (conn)
    print (sql.run_id)
    conn.close()

def execute():
    if sql.run_id is None:
        blind_execute()
        return
    conn = psycopg2.connect(
                dbname = var.mainDBname,
                user = var.user,
                password = var.password,
                host = var.sqlHost,
                port = var.sqlPort
            )

    sql.update_status(conn)

    var.refresh()
    
    global_ping = net.ping (var.global_ip)
    local_ping = net.ping(var.local_ip)
    dns = net.nslookup(var.dns_domain)
    dns_local = net.nslookup(var.local_domain, var.local_dns)
    

    global_ping_id=sql.insert_ping(conn, global_ping, "global")[0]
    local_ping_id = sql.insert_ping(conn, local_ping, "local")[0]
    dns_id = sql.insert_dns (conn, dns)[0]
    local_dns_id = sql.insert_dns (conn, dns_local, "local")[0]


    run_id = sql.run_id[0]

    ids = {"run_id": run_id,
           'global_ping': global_ping_id,
           'local_ping':local_ping_id,
           'global_dns': dns_id,
           'local_dns':local_dns_id,
           }

    sql.add_status(conn, ids)
    print ("Added Results to db")

    conn.close()



def blind_execute():
    conn = psycopg2.connect(
            dbname = var.mainDBname,
            user = var.user,
            password = var.password,
            host = var.sqlHost,
            port = var.sqlPort
            )

    sql.get_run_id(conn)
    if sql.run_id is None:
        sql.init_tables(conn)


    sql.update_status(conn)
    
    global_ping = net.ping (var.global_ip)
    local_ping = net.ping(var.local_ip)
    dns = net.nslookup(var.dns_domain, var.global_dns)
    dns_local = net.nslookup(var.local_domain, var.local_dns)

    tcp_test = net.tcp_test(var.dns_domain)
    http_test = net.curl(var.dns_domain)
    route_test = net.route_track(var.global_ip)
    
    var.refresh()

    global_ping_id=sql.insert_ping(conn, global_ping, "global")[0]
    local_ping_id = sql.insert_ping(conn, local_ping, "local")[0]
    dns_id = sql.insert_dns (conn, dns)[0]
    local_dns_id = sql.insert_dns (conn, dns_local, "local")[0]

    tcp_id = sql.insert_tcp(conn, tcp_test)
    http_id = sql.insert_http(conn, http_test)
    summ, hops = route_test
    route_sum_id, route_hops_id = sql.insert_route(conn, summ, hops)


    run_id = sql.run_id[0]

    ids = {"run_id": run_id,
           'global_ping': global_ping_id,
           'local_ping':local_ping_id,
           'global_dns': dns_id,
           'local_dns':local_dns_id,
           }

    sql.add_status(conn, ids)
    
    print ("Added Results to db")

    conn.close()



def stop():
    print (sql.run_id)
    conn = psycopg2.connect(
                dbname = var.mainDBname,
                user = var.user,
                password = var.password,
                host = var.sqlHost,
                port = var.sqlPort
            )
    sql.exit_status(conn)
    
    conn.close()


def blind_stop():
    conn = psycopg2.connect(
                dbname = var.mainDBname,
                user = var.user,
                password = var.password,
                host = var.sqlHost,
                port = var.sqlPort
            )

    sql.get_run_id(conn)

    print (sql.run_id)

    sql.exit_status(conn)
    conn.close()


def handle_stop(sig, frame):
    print(f"🛑 Caught signal {sig}, stopping...")
    blind_stop()  # call your existing function
    sys.exit(0)

def wait_db():
    for i in range(var.max_retries):
        try:
            conn = psycopg2.connect(
                dbname=var.DBname,
                user=var.rootUser,
                password=var.rootPass,
                host=var.sqlHost,
                port=var.sqlPort
            )
            print("✅ Connected to database")
            conn.close()
            return
        except psycopg2.OperationalError:
            print(f"⏳ Database not ready, retrying in {var.delay}s... ({i+1}/{var.max_retries})")
            time.sleep(var.delay)
    raise Exception("❌ Could not connect to database after several retries")

def main():
    init()
    while True:
        next_run = time.time()+var.running_delay
        try:
            blind_execute()
        except Exception as e:
            print(f"⚠️ Error during execution: {e}")
            wait_db()

        sleep_time = max(0, next_run - time.time())
        time.sleep(sleep_time)
        


if __name__=="__main__":
    # Catch Ctrl+C
    signal.signal(signal.SIGINT, handle_stop)
    # Catch Docker stop
    signal.signal(signal.SIGTERM, handle_stop)
    wait_db()
    try:
        main()
    except Exception as e:
        print(f"⚠️ Error: {e}")
        handle_stop(None,None)




