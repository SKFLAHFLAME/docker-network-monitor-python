import main

while True:
    print ("""
        Select Action
        1. Init
        2. Update
        3. Exit
        4. Exit and Stop
        """)
    option = 0
    try:
        option = int(input ("Select: "))
    except:
        print ("INVALID")

    if option == 1:
        main.init()

    elif option == 2:
        main.execute()
    elif option == 3:
        break
    elif option == 4:
#        main.stop()
        main.blind_stop()
        break
    else:
        print ("SELECT 1-3")
