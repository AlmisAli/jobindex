import time
from django.core.management.base import BaseCommand, CommandError
from django.db import OperationalError, close_old_connections
from notifications.service import claim_message, deliver_message, generate_alert_page
from notifications.transports import validate_configuration
from django.conf import settings

class Command(BaseCommand):
    help = "Generate current opted-in alerts and send a bounded durable outbox batch."

    def add_arguments(self,parser):
        parser.add_argument("--once",action="store_true")
        parser.add_argument("--max-messages",type=int,default=100)

    def handle(self,*args,**options):
        maximum = options["max_messages"]
        if not 1 <= maximum <= 1000:
            raise CommandError("--max-messages must be between 1 and 1000")
        validate_configuration()
        cursor = 0
        failures = 0
        try:
            while True:
                try:
                    _,cursor = generate_alert_page(after_id=cursor,max_searches=100,max_jobs=100)
                    processed = 0
                    for _ in range(maximum):
                        row = claim_message()
                        if row is None:
                            break
                        deliver_message(row)
                        processed += 1
                    self.stdout.write(f"Processed {processed} messages (accepted does not mean delivered).")
                    failures = 0
                except OperationalError:
                    # No raw database exception/parameters: destinations and
                    # token-bearing bodies must never enter operational logs.
                    failures += 1
                    if options["once"] or failures >= 3:
                        raise CommandError("notification_database_unavailable") from None
                    self.stderr.write("notification_database_retry")
                if options["once"]:
                    break
                close_old_connections()
                time.sleep(min(60,max(1,getattr(settings,"NOTIFICATION_POLL_SECONDS",5))))
        except KeyboardInterrupt:
            return
