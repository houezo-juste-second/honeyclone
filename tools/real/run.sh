# Real samples trial. Arg: how many at most. Log: ~/hc-samples/run.txt
rm -rf ~/brr && cp -r /mnt/c/Users/Juste13/honeyclone ~/brr && cd ~/brr && export PATH=/usr/sbin:/usr/bin:/sbin:/bin
python3 vm.py build
python3 -u tools/real/run.py "$@"
