# nanohook

## Webhook server for Nanoleaf lights

This project launches a webhook server that controls a Nanoleaf light array. It's setup to handle a single array, only 2 ops - on & off. Like the plughook container, this is all about allowing my son to control the Nanoleaf using his Elgato Streamdeck.

You pass a few variables into the container, and have the option to set the hook names (ie you can use random strings to secure access). Check out the included example docker-compose file to see the details. Add an action to your buttons that load a web page in the background, drop in the URL for each of your webhooks, and boom, you're set.

## Settings

- HOST (required): the Nanoleaf's hostname or IP address.
- AUTH_TOKEN (required): a Nanoleaf API auth token.
- ON_HOOK / OFF_HOOK: the hook names, so the URLs are `http://your-host:8080/hook/ON_HOOK` and `.../hook/OFF_HOOK`. The defaults are `onhook` and `offhook`; use random strings instead.
- EFFECT (default `Hip Hop`): the effect to select when turning on.
- BRIGHTNESS (0-100, default 25): brightness when turning on.
- DEBUG=1 for more detail in the logs. The auth token is never logged.

A hook call answers 200 when the Nanoleaf switched, 502 if it couldn't be reached or refused the request, and 404 for an unknown hook.

## Health check

The image has a Docker HEALTHCHECK: the container shows as `unhealthy` if the web server stops answering.
