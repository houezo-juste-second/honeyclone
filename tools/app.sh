# Starts the app inside Ubuntu, in the background. Log: ~/br-app.log
pkill -f "python3 app.py" ; cd /mnt/c/Users/Juste13/honeyclone
rm -rf ~/br && cp -r /mnt/c/Users/Juste13/honeyclone ~/br && cd ~/br && python3 tools/demo.py && python3 vm.py build > /dev/null
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
nohup python3 app.py > ~/br-app.log 2>&1 &
sleep 1; cat ~/br-app.log
