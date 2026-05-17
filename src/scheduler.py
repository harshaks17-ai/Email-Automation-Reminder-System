import datetime as dt
import os  
import uuid
import logging
from dateutil.rrule import rrulestr
from sqlalchemy.orm import Session
from src.models import Reminder, Message, Contact, Campaign, Template
from src.renderer import render_email

logger = logging.getLogger("SystemLogger")

async def plan_next_fires(db: Session, now_utc: dt.datetime):
    reminders = db.query(Reminder).filter(Reminder.active == True).all()
    for r in reminders:
        start = r.start_at_utc
        last = r.last_fired_at_utc
        
        next_fire = None
        if r.rrule:
            try:
                rule = rrulestr(r.rrule, dtstart=start)
                next_fire = rule.after(last or (start - dt.timedelta(seconds=1)), inc=True)
            except Exception as e:
                logger.error(f"Error parsing rrule for reminder {r.id}: {e}")
                continue
        else:
            next_fire = start if not last else None

        if next_fire and next_fire <= now_utc:
            exists = db.query(Message).filter(
                Message.campaign_id == r.campaign_id, 
                Message.contact_id == r.contact_id, 
                Message.scheduled_at_utc == next_fire
            ).first()
            
            if not exists:
                msg_id = str(uuid.uuid4())
                db.add(Message(
                    id=msg_id, 
                    campaign_id=r.campaign_id, 
                    contact_id=r.contact_id, 
                    scheduled_at_utc=next_fire, 
                    status='scheduled',
                    subject=r.title  
                ))
                r.last_fired_at_utc = now_utc
                logger.info(f"Scheduled message queued successfully: {msg_id}")
    db.commit()

async def dispatch_due(db: Session, now_utc: dt.datetime):
    # Phase B: Compile layouts and process deliveries
    due_messages = db.query(Message).filter(Message.status == 'scheduled', Message.scheduled_at_utc <= now_utc).all()
    for msg in due_messages:
        contact = db.query(Contact).filter(Contact.id == msg.contact_id).first()
        campaign = db.query(Campaign).filter(Campaign.id == msg.campaign_id).first()
        template = db.query(Template).filter(Template.id == campaign.template_id).first() if campaign else None
        
        if contact and template:
            if contact.unsubscribed:
                msg.status = 'failed'
                msg.error = "User unsubscribed."
                continue
                
            # 1. Read your template text file dynamically
            template_path = "templates/email_template.txt"
            if os.path.exists(template_path):
                with open(template_path, "r", encoding="utf-8") as f:
                    body_layout = f.read()
            else:
                body_layout = template.body_md

            # 2. Compile layout structures via src/renderer.py
            subj, html = render_email(
                template.subject, 
                body_layout, 
                {
                  "name": contact.name, 
                  "title": msg.subject or "Scheduled Automation Event", 
                  "current_date": now_utc.strftime("%Y-%m-%d %H:%M:%S")
                }
            )
            
            # 3. DIRECT FILE WRITER: Wrapped inside a clean HTML structural email card framework
            output_filename = f"outputs/email_{msg.id[:8]}.html"
            
            email_frame = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <style>
        body {{ 
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; 
            background-color: #f4f6f9; 
            color: #333333; 
            margin: 0; 
            padding: 40px 20px; 
        }}
        .email-container {{ 
            max-width: 600px; 
            background: #ffffff; 
            margin: 0 auto; 
            padding: 30px; 
            border-radius: 8px; 
            border: 1px solid #e1e4e8; 
            box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05); 
        }}
        hr {{ 
            border: 0; 
            border-top: 1px solid #e1e4e8; 
            margin: 20px 0; 
        }}
        h1 {{ 
            color: #1e3a8a; 
            font-size: 22px; 
            margin-top: 0; 
            margin-bottom: 15px;
        }}
        h3 {{ 
            color: #4b5563; 
            font-size: 15px; 
            margin: 0 0 5px 0; 
        }}
        .subject-line {{
            font-size: 16px;
            color: #111827;
            font-weight: bold;
        }}
        ul {{ 
            padding-left: 20px; 
            color: #4b5563; 
        }}
        li {{
            margin-bottom: 6px;
        }}
        strong {{ 
            color: #111827; 
        }}
    </style>
</head>
<body>
    <div class="email-container">
        <h3>Subject:</h3>
        <span class="subject-line">{subj}</span>
        <hr>
        {html}
    </div>
</body>
</html>
"""
            with open(output_filename, "w", encoding="utf-8") as out_file:
                out_file.write(email_frame)
            
            # 4. Standard log alert in terminal
            print(f"\n🚀 [DRY RUN SIMULATION DELIVERED] -> Saved to {output_filename}\n")
            
            msg.status = 'sent'
            msg.sent_at_utc = now_utc
            msg.subject = subj
        else:
            msg.status = 'failed'
            msg.error = "Missing relational templates or data references."
            print(f"⚠️ Skipping message {msg.id}: Contact exists? {contact is not None}, Template exists? {template is not None}")
    db.commit()