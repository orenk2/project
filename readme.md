# for insatlling the requirements 

pip install -r requirements.txt
python3 -m pip install -r requirements.txt

3 how to build the docker

cd server
docker build -t server .
docker build -t servernetworks -f Dockerfile.network .

docker run -p 9999:9999/udp server
docker run servernetworks