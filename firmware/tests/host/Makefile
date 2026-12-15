# Host-Test der angepassten RC-Switch-Bibliothek (laeuft auf dem PC, keine Hardware noetig)
CXX ?= g++

test: test_rcswitch
	./test_rcswitch

test_rcswitch: test_rcswitch.cpp mock/Arduino.h ../../libraries/RCSwitch/RCSwitch.cpp ../../libraries/RCSwitch/RCSwitch.h
	$(CXX) -std=c++11 -O1 -DARDUINO=100 -Imock -o test_rcswitch test_rcswitch.cpp

clean:
	rm -f test_rcswitch
