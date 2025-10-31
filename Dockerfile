FROM python:3.13
# Copy dependencies file (if applicable)
COPY requirements.txt . 
# Install dependencies
RUN pip install -r requirements.txt

ADD . /src
RUN pip install kopf
#CMD kopf run /src/example.py --verbose
CMD kopf run /src/handle.py --verbose
