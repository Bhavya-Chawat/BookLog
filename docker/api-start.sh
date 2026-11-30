#!/bin/sh
# The app looks for the Firebase key in the project folder. It is never built into
# the image; if docker/keys has it, it is copied in when the container starts.
if [ -f /keys/booklog-firebase-key.json ]; then
    cp /keys/booklog-firebase-key.json /app/booklog-firebase-key.json
fi
exec "$@"
