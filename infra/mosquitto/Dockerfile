FROM eclipse-mosquitto:2

# create password file at build-time
RUN mosquitto_passwd -b -c /mosquitto/config/passwords panel panelpass && \
    mosquitto_passwd -b /mosquitto/config/passwords backend backendpass

COPY mosquitto.conf /mosquitto/config/mosquitto.conf
COPY aclfile /mosquitto/config/aclfile
