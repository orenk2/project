# after all will work we will try to move to a slim version of docker image
FROM python:3.10.10

# Set the working directory in the container
WORKDIR /app

# Copy the current directory contents into the container at /app
COPY . /app

# Install any needed dependencies specified in requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

# Expose all service ports
EXPOSE 9001/tcp
EXPOSE 9999/udp
EXPOSE 9998/udp
EXPOSE 9997/udp
EXPOSE 9996/udp

# for prints
ENV PYTHONUNBUFFERED=1

# CMD is intentionally omitted here — each service defines its own command in docker-compose.yml