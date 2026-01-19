# after all will work we will try to move to a slim version of docker image
FROM python:3.8.10
# Set the working directory in the container
WORKDIR /app
# Copy the current directory contents into the container at /app
COPY . /app
# Install any needed dependencies specified in requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
# Make port 8080 available to the world outside this container
EXPOSE 8080
# Define environment variable
#ENV NAME World
# Run app.py when the container launches
CMD [ "python", "main.py"]