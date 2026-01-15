"""Initial schema

Revision ID: 001_initial
Revises: 
Create Date: 2024-01-01 00:00:00.000000

"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision = '001_initial'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create enum types
    op.execute("CREATE TYPE invoice_status AS ENUM ('draft', 'issued', 'paid', 'failed', 'void')")
    op.execute("CREATE TYPE ledger_entry_type AS ENUM ('debit', 'credit')")
    op.execute("CREATE TYPE payment_attempt_status AS ENUM ('pending', 'succeeded', 'failed', 'cancelled')")
    op.execute("CREATE TYPE webhook_event_type AS ENUM ('invoice.issued', 'invoice.paid', 'invoice.failed', 'invoice.voided', 'payment.succeeded', 'payment.failed')")

    # Organizations
    op.create_table(
        'organizations',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
    )

    # Billing accounts
    op.create_table(
        'billing_accounts',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('organization_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('currency', sa.String(3), nullable=False, server_default='USD'),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
    )
    op.create_index('ix_billing_accounts_organization_id', 'billing_accounts', ['organization_id'])

    # Invoices
    op.create_table(
        'invoices',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('billing_account_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('invoice_number', sa.String(50), nullable=False),
        sa.Column('status', sa.Enum('draft', 'issued', 'paid', 'failed', 'void', name='invoice_status'), nullable=False, server_default='draft'),
        sa.Column('amount', sa.Numeric(19, 4), nullable=False),
        sa.Column('currency', sa.String(3), nullable=False, server_default='USD'),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('issued_at', sa.DateTime(), nullable=True),
        sa.Column('paid_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['billing_account_id'], ['billing_accounts.id']),
        sa.CheckConstraint('amount > 0', name='invoice_amount_positive'),
    )
    op.create_index('ix_invoices_billing_account_id', 'invoices', ['billing_account_id'])
    op.create_index('ix_invoices_invoice_number', 'invoices', ['invoice_number'], unique=True)
    op.create_index('ix_invoices_status', 'invoices', ['status'])

    # Payment attempts
    op.create_table(
        'payment_attempts',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('billing_account_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('invoice_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('idempotency_key', sa.String(255), nullable=False),
        sa.Column('status', sa.Enum('pending', 'succeeded', 'failed', 'cancelled', name='payment_attempt_status'), nullable=False, server_default='pending'),
        sa.Column('amount', sa.Numeric(19, 4), nullable=False),
        sa.Column('currency', sa.String(3), nullable=False, server_default='USD'),
        sa.Column('payment_method', sa.String(50), nullable=True),
        sa.Column('external_payment_id', sa.String(255), nullable=True),
        sa.Column('failure_reason', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=False),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(['billing_account_id'], ['billing_accounts.id']),
        sa.ForeignKeyConstraint(['invoice_id'], ['invoices.id']),
        sa.CheckConstraint('amount > 0', name='payment_amount_positive'),
        sa.UniqueConstraint('billing_account_id', 'idempotency_key', name='unique_idempotency_per_account'),
    )
    op.create_index('ix_payment_attempts_billing_account_id', 'payment_attempts', ['billing_account_id'])
    op.create_index('ix_payment_attempts_invoice_id', 'payment_attempts', ['invoice_id'])
    op.create_index('ix_payment_attempts_idempotency_key', 'payment_attempts', ['idempotency_key'])
    op.create_index('ix_payment_attempts_status', 'payment_attempts', ['status'])

    # Ledger entries
    op.create_table(
        'ledger_entries',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('billing_account_id', postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column('entry_type', sa.Enum('debit', 'credit', name='ledger_entry_type'), nullable=False),
        sa.Column('amount', sa.Numeric(19, 4), nullable=False),
        sa.Column('currency', sa.String(3), nullable=False, server_default='USD'),
        sa.Column('invoice_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('payment_attempt_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['billing_account_id'], ['billing_accounts.id']),
        sa.ForeignKeyConstraint(['invoice_id'], ['invoices.id']),
        sa.ForeignKeyConstraint(['payment_attempt_id'], ['payment_attempts.id']),
        sa.CheckConstraint('amount > 0', name='ledger_amount_positive'),
        sa.CheckConstraint('invoice_id IS NOT NULL OR payment_attempt_id IS NOT NULL', name='ledger_must_reference_transaction'),
    )
    op.create_index('ix_ledger_entries_billing_account_id', 'ledger_entries', ['billing_account_id'])
    op.create_index('ix_ledger_entries_invoice_id', 'ledger_entries', ['invoice_id'])
    op.create_index('ix_ledger_entries_payment_attempt_id', 'ledger_entries', ['payment_attempt_id'])
    op.create_index('ix_ledger_entries_created_at', 'ledger_entries', ['created_at'])
    op.create_index('idx_ledger_billing_account_created', 'ledger_entries', ['billing_account_id', 'created_at'])

    # Webhook events
    op.create_table(
        'webhook_events',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('event_id', sa.String(255), nullable=False),
        sa.Column('event_type', sa.Enum('invoice.issued', 'invoice.paid', 'invoice.failed', 'invoice.voided', 'payment.succeeded', 'payment.failed', name='webhook_event_type'), nullable=False),
        sa.Column('invoice_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('payment_attempt_id', postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column('payload', sa.Text(), nullable=False),
        sa.Column('processed_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['invoice_id'], ['invoices.id']),
        sa.ForeignKeyConstraint(['payment_attempt_id'], ['payment_attempts.id']),
        sa.CheckConstraint('invoice_id IS NOT NULL OR payment_attempt_id IS NOT NULL', name='webhook_must_reference_entity'),
    )
    op.create_index('ix_webhook_events_event_id', 'webhook_events', ['event_id'], unique=True)
    op.create_index('ix_webhook_events_event_type', 'webhook_events', ['event_type'])
    op.create_index('ix_webhook_events_invoice_id', 'webhook_events', ['invoice_id'])
    op.create_index('ix_webhook_events_payment_attempt_id', 'webhook_events', ['payment_attempt_id'])
    op.create_index('ix_webhook_events_created_at', 'webhook_events', ['created_at'])
    op.create_index('idx_webhook_created', 'webhook_events', ['created_at'])


def downgrade() -> None:
    op.drop_table('webhook_events')
    op.drop_table('ledger_entries')
    op.drop_table('payment_attempts')
    op.drop_table('invoices')
    op.drop_table('billing_accounts')
    op.drop_table('organizations')
    
    op.execute("DROP TYPE webhook_event_type")
    op.execute("DROP TYPE payment_attempt_status")
    op.execute("DROP TYPE ledger_entry_type")
    op.execute("DROP TYPE invoice_status")
