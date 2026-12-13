import click
from flask.cli import with_appcontext
from .extensions import db
from .models import Employee


@click.command("create-admin")
@click.option("--name", prompt="Full name")
@click.option("--email", prompt="Email")
@click.password_option()
@with_appcontext
def create_admin(name, email, password):
    email = email.strip().lower()
    if Employee.query.filter_by(email=email).first():
        click.echo("User with this email already exists.")
        return
    admin = Employee(full_name=name.strip(), email=email, role="Admin")
    admin.set_password(password)
    db.session.add(admin)
    db.session.commit()
    click.echo(f"Admin created: {email}")


@click.command("create-employee")
@click.option("--name", prompt="Full name")
@click.option("--email", prompt="Email")
@click.password_option()
@with_appcontext
def create_employee(name, email, password):
    email = email.strip().lower()
    if Employee.query.filter_by(email=email).first():
        click.echo("User with this email already exists.")
        return
    emp = Employee(full_name=name.strip(), email=email, role="Employee")
    emp.set_password(password)
    db.session.add(emp)
    db.session.commit()
    click.echo(f"Employee created: {email}")

@click.command("seed-demo")
@click.password_option(help="Password for all demo accounts.")
@with_appcontext
def seed_demo(password):
    """Create demo accounts and sample leave requests (safe to re-run)."""
    from datetime import date
    from .models import LeaveRequest

    accounts = (
        ("System Admin", "admin@example.com", "Admin"),
        ("Employee One", "emp1@example.com", "Employee"),
        ("Employee Two", "emp2@example.com", "Employee"),
    )
    users = {}
    for name, email, role in accounts:
        user = Employee.query.filter_by(email=email).first()
        if user is None:
            user = Employee(full_name=name, email=email, role=role)
            user.set_password(password)
            db.session.add(user)
        users[email] = user
    db.session.flush()

    if LeaveRequest.query.count() == 0:
        e1, e2 = users["emp1@example.com"], users["emp2@example.com"]
        db.session.add_all([
            LeaveRequest(employee_id=e1.id, leave_type="Casual", start_date=date(2026, 12, 20),
                         end_date=date(2026, 12, 22), reason="Family function"),
            LeaveRequest(employee_id=e1.id, leave_type="Sick", start_date=date(2026, 11, 3),
                         end_date=date(2026, 11, 4), reason="Fever", status="Approved",
                         admin_comment="Get well soon"),
            LeaveRequest(employee_id=e2.id, leave_type="Annual", start_date=date(2027, 1, 5),
                         end_date=date(2027, 1, 9), reason="Vacation"),
            LeaveRequest(employee_id=e2.id, leave_type="Casual", start_date=date(2026, 11, 18),
                         end_date=date(2026, 11, 18), reason="Personal work", status="Rejected",
                         admin_comment="Project deadline"),
        ])
    db.session.commit()
    click.echo("Demo data ready: admin@example.com, emp1@example.com, emp2@example.com")
