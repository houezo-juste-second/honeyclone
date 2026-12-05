d=$(mktemp -d); cd $d; openssl genrsa -out k 2048 2>/dev/null
OPENSSL_CONF=/nonexistent openssl req -new -key k -subj /CN=x.example > csr 2>err; echo "req exit $? $(head -c 150 err)"
ls -la /usr/lib/ssl/openssl.cnf /etc/ssl/openssl.cnf 2>&1 | head -3; rm -rf $d
