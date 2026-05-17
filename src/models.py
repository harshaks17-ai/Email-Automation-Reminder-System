from sqlalchemy import Column, String, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.orm import DeclarativeBase

class Base(DeclarativeBase):
    pass

class Contact(Base):
    __tablename__ = 'contacts'
    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, nullable=False)
    unsubscribed = Column(Boolean, default=False)

class Template(Base):
    __tablename__ = 'templates'
    id = Column(String, primary_key=True)
    name = Column(String, unique=True, nullable=False)
    subject = Column(String, nullable=False)
    body_md = Column(Text, nullable=False)

class Campaign(Base):
    __tablename__ = 'campaigns'
    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    template_id = Column(String, ForeignKey('templates.id'))

class Reminder(Base):
    __tablename__ = 'reminders'
    id = Column(String, primary_key=True)
    title = Column(String, nullable=False)
    contact_id = Column(String, ForeignKey('contacts.id'))
    campaign_id = Column(String, ForeignKey('campaigns.id'))
    start_at_utc = Column(DateTime, nullable=False)
    rrule = Column(String, nullable=True)
    active = Column(Boolean, default=True)
    last_fired_at_utc = Column(DateTime, nullable=True)

class Message(Base):
    __tablename__ = 'messages'
    id = Column(String, primary_key=True)
    campaign_id = Column(String, ForeignKey('campaigns.id'))
    contact_id = Column(String, ForeignKey('contacts.id'))
    scheduled_at_utc = Column(DateTime, nullable=False)
    sent_at_utc = Column(DateTime, nullable=True)
    status = Column(String, default='scheduled') # scheduled | sent | failed
    subject = Column(String, nullable=True)
    error = Column(String, nullable=True)