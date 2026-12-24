#!/usr/bin/env python
"""
Create demo account for FoodSavo testing
"""
import sys
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.database import engine
from app.models.db_models import (
    Base, User, Organization, Subscription, SubscriptionPlan, 
    UserRole, SubscriptionStatus
)
from app.auth import hash_password

def create_demo_account():
    """Create demo account in database"""
    
    # Create tables if they don't exist
    Base.metadata.create_all(bind=engine)
    
    # Get database session
    from app.database import SessionLocal
    db = SessionLocal()
    
    try:
        # Check if demo account already exists
        existing = db.query(User).filter(User.email == 'demo@foodsavo.com').first()
        if existing:
            print('✓ Demo account already exists')
            print(f'  Email: demo@foodsavo.com')
            print(f'  Password: Demo@123456')
            return
        
        print('Creating demo account...')
        
        # Create organization
        org = Organization(
            name='Demo Kitchen',
            business_type='restaurant',
            email='demo@foodsavo.com',
        )
        db.add(org)
        db.flush()
        print(f'  ✓ Organization created (ID: {org.id})')
        
        # Create user
        user = User(
            organization_id=org.id,
            email='demo@foodsavo.com',
            password_hash=hash_password('Demo@123456'),
            full_name='Demo User',
            role=UserRole.OWNER,
            is_active=True,
        )
        db.add(user)
        db.flush()
        print(f'  ✓ User created (ID: {user.id})')
        
        # Create or get Starter plan
        plan = db.query(SubscriptionPlan).filter(
            SubscriptionPlan.name == 'Starter'
        ).first()
        
        if not plan:
            plan = SubscriptionPlan(
                name='Starter',
                description='Starter plan - 1 location',
                monthly_price=14900,
                annual_price=159900,
                max_locations=1,
                max_users=5,
                features='{"demand_prediction": true, "waste_tracking": true, "basic_analytics": true}'
            )
            db.add(plan)
            db.flush()
            print(f'  ✓ Subscription plan created (ID: {plan.id})')
        
        # Create subscription (14-day trial)
        trial_end = datetime.utcnow() + timedelta(days=14)
        subscription = Subscription(
            organization_id=org.id,
            plan_id=plan.id,
            status=SubscriptionStatus.TRIAL,
            trial_end_date=trial_end,
        )
        db.add(subscription)
        db.flush()
        print(f'  ✓ Subscription created (Trial ends: {trial_end.strftime("%Y-%m-%d")})')
        
        db.commit()
        
        print('\n✅ Demo account created successfully!')
        print('\n📝 Login Credentials:')
        print('   Email: demo@foodsavo.com')
        print('   Password: Demo@123456')
        print('\n🔗 Access at: http://localhost:3000/login')
        
    except Exception as e:
        db.rollback()
        print(f'❌ Error creating demo account: {e}')
        sys.exit(1)
    finally:
        db.close()

if __name__ == '__main__':
    create_demo_account()
