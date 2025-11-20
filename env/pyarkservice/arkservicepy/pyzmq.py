import zmq
import json
import time
context = zmq.Context()
socket = context.socket(zmq.DEALER)
socket.setsockopt(zmq.LINGER,0)
socket.setsockopt(zmq.ROUTING_ID,b'088898')
server_address = "tcp://127.0.0.1:60004"
socket.connect(server_address);
print(f"connected to server at {server_address}")
start_data={"args":{"exec":1,"offscreen":False,"randomSeed":0,"timestep":1.5,"realtime":True,"scenarios":["D:/dev/xuance_ark/scen/timeline/timeline_demo.txt"],"simType":1},"fn":"start"}


try:
    user_input = int(input("number:"))
    if user_input == 1:
        serialized_data = json.dumps(start_data,ensure_ascii=False).encode('utf-8')
        socket.send(serialized_data)
        print(f"Sent:{serialized_data}")
        routing_id,reply = socket.recv_multipart();
        
        print(f"Received:{reply}")
        data_j = json.loads(reply.decode('utf-8'))
        
        uuid_data = (data_j.get('data')).get('uuid')
        print(f"uui:{uuid_data}")
        
    while True:
        user_input = int(input("number:"))        
        if user_input == 2:
            pause = {"fn":"pause","uuid":uuid_data}
            pause_data = json.dumps(pause,ensure_ascii=False).encode('utf-8')
        if user_input == 3:
            resume = {"fn":"resume","uuid":uuid_data}
            pause_data = json.dumps(resume,ensure_ascii=False).encode('utf-8')
        if user_input == 4:
            resume = {"fn":"simulationtimeswitch","rate":False,"uuid":uuid_data}
            pause_data = json.dumps(resume,ensure_ascii=False).encode('utf-8')
        if user_input == 5:
            resume = {"fn":"simulationtimeswitch","rate":True,"uuid":uuid_data}
            pause_data = json.dumps(resume,ensure_ascii=False).encode('utf-8')
        if user_input == 6:
            resume = {"fn":"customizedsituation","time":6,"uuid":uuid_data}
            pause_data = json.dumps(resume,ensure_ascii=False).encode('utf-8')
        if user_input == 7:
            resume = {"fn":"changesituation","rate":0,"uuid":uuid_data}
            pause_data = json.dumps(resume,ensure_ascii=False).encode('utf-8')
        if user_input == 8:
            resume = {"fn":"changesituation","rate":1,"uuid":uuid_data}
            pause_data = json.dumps(resume,ensure_ascii=False).encode('utf-8')
        if user_input == 0:
            stop = {"fn":"stop","uuid":uuid_data}
            pause_data = json.dumps(stop,ensure_ascii=False).encode('utf-8')
        socket.send(pause_data)
except KeyboardInterrupt:
    print("Client exiting")
finally:
    socket.close()
    context.term()