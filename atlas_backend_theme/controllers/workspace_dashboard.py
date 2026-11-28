from datetime import timedelta
import logging

from dateutil.relativedelta import relativedelta

from odoo import _, fields, http, modules
from odoo.http import request
from odoo.tools import html2plaintext
from odoo.tools.misc import format_datetime

_logger = logging.getLogger(__name__)


class AtlasWorkspaceDashboardController(http.Controller):

    @http.route('/atlas_backend_theme/workspace/data', type='jsonrpc', auth='user')
    def atlas_workspace_data(self):
        company = request.env.company
        today = fields.Date.context_today(request.env.user)
        periods = [today.replace(day=1) - relativedelta(months=index) for index in range(6, -1, -1)]
        period_keys = [period.strftime('%Y-%m') for period in periods]
        show_finance = self._show_finance_metrics()

        empty_summary = {
            'title': _('Monthly Revenue'),
            'subtitle': '',
            'amount': 0.0,
            'delta_pct': False,
            'labels': [],
            'series': [],
            'action': False,
        }
        summary = empty_summary
        if show_finance:
            summary = self._safe_workspace_section(
                'summary',
                lambda: self._get_summary(company, today, periods, period_keys),
                empty_summary,
            )

        activity_snapshot = self._safe_workspace_section(
            'activity_snapshot',
            lambda: self._get_activity_snapshot(today),
            {
                'summary': {'total': 0, 'overdue': 0, 'today': 0, 'planned': 0},
                'items': [],
                'groups': [],
            },
        )
        activity_summary = activity_snapshot['summary']

        payload = {
            'currency_id': company.currency_id.id,
            'show_finance': show_finance,
            'summary': summary,
            'quick_actions': self._safe_workspace_section(
                'quick_actions', lambda: self._get_quick_actions(company), []
            ),
            'user_cards': self._safe_workspace_section(
                'user_cards',
                lambda: self._get_user_cards(company, today, activity_summary['total']),
                [],
            ),
            'activity_summary': activity_summary,
            'recent_document_groups': self._safe_workspace_section(
                'recent_document_groups', lambda: self._get_recent_document_groups(company), []
            ),
            'activities': self._safe_workspace_section(
                'activities', lambda: activity_snapshot['items'], []
            ),
            'activity_groups': self._safe_workspace_section(
                'activity_groups', lambda: activity_snapshot['groups'], []
            ),
        }
        return payload

    @http.route('/atlas_backend_theme/workspace/discuss_preview', type='jsonrpc', auth='user')
    def atlas_workspace_discuss_preview(self):
        rows, total = self._safe_workspace_section(
            'discuss_chat_preview',
            self._get_discuss_chat_preview,
            ([], 0),
        )
        return {'rows': rows, 'total': total}

    @http.route('/atlas_backend_theme/workspace/team_activities', type='jsonrpc', auth='user')
    def atlas_workspace_team_activities(self):
        today = fields.Date.context_today(request.env.user)
        return self._safe_workspace_section(
            'team_activities',
            lambda: self._get_activities(today, team=True),
            [],
        )

    def _safe_workspace_section(self, name, callback, default):
        try:
            return callback()
        except Exception:
            _logger.exception('Atlas workspace %s failed', name)
            return default

    def _get_discuss_chat_preview(self, limit=4):
        """Recent Discuss threads for the current user (prioritize unread).

        Returns (preview_rows, total_matching_rows). Preview is capped so the
        workspace stays compact; full history lives in Discuss.
        """
        channel_model = self._get_model('discuss.channel')
        member_model = self._get_model('discuss.channel.member')
        if (
            channel_model is None
            or member_model is None
            or not self._has_read_access(channel_model)
            or not self._has_read_access(member_model)
        ):
            return [], 0

        partner = request.env.user.partner_id
        if not partner:
            return [], 0

        members = member_model.search(
            [
                ('partner_id', '=', partner.id),
                ('channel_id.active', '=', True),
            ],
            limit=48,
        )
        members = members.sorted(
            key=lambda m: (
                m.channel_id.last_interest_dt
                or m.channel_id.create_date
                or fields.Datetime.from_string('1970-01-01 00:00:00'),
                m.channel_id.id or 0,
            ),
            reverse=True,
        )

        message_model = self._get_model('mail.message')
        if message_model is None or not self._has_read_access(message_model):
            return [], 0

        channel_ids = members.channel_id.ids
        if not channel_ids:
            return [], 0

        def latest_message_ids(extra_domain):
            domain = [
                ('model', '=', 'discuss.channel'),
                ('res_id', 'in', channel_ids),
                *extra_domain,
            ]
            return dict(message_model._read_group(
                domain,
                ['res_id'],
                ['id:max'],
                limit=len(channel_ids),
            ))

        latest_ids = latest_message_ids([
            ('message_type', '!=', 'user_notification'),
        ])
        messages_by_id = {
            message.id: message
            for message in message_model.browse(set(latest_ids.values()))
        }

        rows = []
        for member in members:
            channel = member.channel_id
            if not channel:
                continue

            last_msg = messages_by_id.get(latest_ids.get(channel.id))
            if not last_msg:
                continue

            unread = int(member.message_unread_counter or 0)
            title = member.custom_channel_name or channel.display_name or channel.name or _('Discuss')
            author = (
                (last_msg.author_id.name if last_msg.author_id else None)
                or last_msg.email_from
                or _('Someone')
            )
            body = html2plaintext(last_msg.body or '').strip()
            if len(body) > 200:
                body = body[:197] + '…'

            date_label = ''
            if last_msg.date:
                date_label = format_datetime(
                    request.env,
                    last_msg.date,
                    tz=request.env.user.tz,
                    dt_format='short',
                )

            rows.append({
                'id': channel.id,
                'message_id': last_msg.id,
                'title': title,
                'author': author,
                'preview': body or _('(no text)'),
                'date_label': date_label,
                'unread': unread,
                'channel_type': channel.channel_type or 'channel',
                'action': {
                    'type': 'ir.actions.client',
                    'tag': 'mail.action_discuss',
                    'context': {
                        'active_id': 'discuss.channel_%s' % channel.id,
                    },
                },
            })

        rows.sort(
            key=lambda r: (
                0 if r['unread'] else 1,
                -min(r['unread'], 9999),
                -r['message_id'],
            )
        )
        total = len(rows)
        return rows[:limit], total

    def _get_summary(self, company, today, periods, period_keys):
        sale_report_model = self._get_model('sale.report')
        account_move_model = self._get_model('account.move')
        sale_order_model = self._get_model('sale.order')
        next_month = today.replace(day=1) + relativedelta(months=1)
        rolling_start = today - relativedelta(days=89)
        rolling_previous_start = rolling_start - relativedelta(days=90)

        if sale_report_model is not None and self._has_read_access(sale_report_model):
            series = {key: 0.0 for key in period_keys}
            aggregation_start = min(periods[0], rolling_previous_start)
            daily_totals = sale_report_model._read_group([
                ('company_id', '=', company.id),
                ('state', '=', 'sale'),
                ('date', '>=', fields.Datetime.to_string(aggregation_start)),
                ('date', '<', fields.Datetime.to_string(next_month)),
            ], ['date:day'], ['price_total:sum'], limit=240)
            current = 0.0
            previous = 0.0
            for grouped_date, amount in daily_totals:
                day = fields.Date.to_date(grouped_date)
                month_key = day.strftime('%Y-%m')
                if month_key in series:
                    series[month_key] += amount
                if rolling_start <= day <= today:
                    current += amount
                elif rolling_previous_start <= day < rolling_start:
                    previous += amount
            return {
                'title': _('Monthly Revenue'),
                'subtitle': _('Confirmed sales over the last 90 days'),
                'amount': current,
                'delta_pct': self._compute_delta(current, previous),
                'labels': [period.strftime('%b') for period in periods],
                'series': [series[key] for key in period_keys],
                'action': {
                    'type': 'ir.actions.act_window',
                    'name': _('Sales Analysis'),
                    'res_model': 'sale.report',
                    'views': [[False, 'graph'], [False, 'pivot']],
                    'view_mode': 'graph,pivot',
                    'domain': [
                        ['company_id', '=', company.id],
                        ['state', '=', 'sale'],
                        ['date', '>=', fields.Datetime.to_string(rolling_start)],
                    ],
                },
            }

        if account_move_model is not None and self._has_read_access(account_move_model):
            series = {key: 0.0 for key in period_keys}
            monthly_totals = account_move_model._read_group([
                ('company_id', '=', company.id),
                ('state', '=', 'posted'),
                ('move_type', 'in', ['out_invoice', 'out_receipt', 'out_refund']),
                ('date', '>=', periods[0]),
                ('date', '<', next_month),
            ], ['date:month'], ['amount_total_signed:sum'], limit=7)
            for grouped_date, amount in monthly_totals:
                series[grouped_date.strftime('%Y-%m')] += amount
            values = [series[key] for key in period_keys]
            current = values[-1]
            previous = values[-2] if len(values) > 1 else 0.0
            return {
                'title': _('Monthly Revenue'),
                'subtitle': _('Posted customer invoices this month'),
                'amount': current,
                'delta_pct': self._compute_delta(current, previous),
                'labels': [period.strftime('%b') for period in periods],
                'series': values,
                'action': {
                    'type': 'ir.actions.act_window',
                    'name': _('Customer Invoices'),
                    'res_model': 'account.move',
                    'views': [[False, 'list'], [False, 'form']],
                    'view_mode': 'list,form',
                    'domain': [
                        ['company_id', '=', company.id],
                        ['state', '=', 'posted'],
                        ['move_type', 'in', ['out_invoice', 'out_receipt', 'out_refund']],
                        ['date', '>=', today.replace(day=1).isoformat()],
                        ['date', '<', next_month.isoformat()],
                    ],
                },
            }

        if sale_order_model is not None and self._has_read_access(sale_order_model):
            series = {key: 0.0 for key in period_keys}
            monthly_totals = sale_order_model._read_group([
                ('company_id', '=', company.id),
                ('state', '=', 'sale'),
                ('date_order', '>=', fields.Datetime.to_string(periods[0])),
                ('date_order', '<', fields.Datetime.to_string(next_month)),
            ], ['date_order:month'], ['amount_total:sum'], limit=7)
            for grouped_date, amount in monthly_totals:
                series[grouped_date.strftime('%Y-%m')] += amount
            values = [series[key] for key in period_keys]
            current = values[-1]
            previous = values[-2] if len(values) > 1 else 0.0
            return {
                'title': _('Monthly Revenue'),
                'subtitle': _('Confirmed sales orders this month'),
                'amount': current,
                'delta_pct': self._compute_delta(current, previous),
                'labels': [period.strftime('%b') for period in periods],
                'series': values,
                'action': {
                    'type': 'ir.actions.act_window',
                    'name': _('Sales Orders'),
                    'res_model': 'sale.order',
                    'views': [[False, 'list'], [False, 'form']],
                    'view_mode': 'list,form',
                    'domain': [
                        ['company_id', '=', company.id],
                        ['state', '=', 'sale'],
                        ['date_order', '>=', fields.Datetime.to_string(today.replace(day=1))],
                        ['date_order', '<', fields.Datetime.to_string(next_month)],
                    ],
                },
            }

        return {
            'title': _('Monthly Revenue'),
            'subtitle': _('No revenue source is available for this user'),
            'amount': 0.0,
            'delta_pct': False,
            'labels': [period.strftime('%b') for period in periods],
            'series': [0.0] * len(period_keys),
            'action': False,
        }


    def _get_activity_snapshot(self, today):
        """Load current-user activities once for cards, charts, and document groups."""
        activity_model = self._get_model('mail.activity')
        if activity_model is None or not self._has_read_access(activity_model):
            return {
                'summary': {'total': 0, 'overdue': 0, 'today': 0, 'planned': 0},
                'items': [],
                'groups': [],
            }

        activities = activity_model.search_fetch([
            ('user_id', '=', request.env.user.id),
            ('active', '=', True),
        ], [
            'activity_type_id',
            'date_deadline',
            'note',
            'res_id',
            'res_model',
            'res_model_id',
            'res_name',
            'summary',
        ], order='date_deadline asc, id asc', limit=1000)
        related_actions = self._get_related_record_actions(activities)
        visible = activities.filtered(
            lambda activity: (activity.res_model, activity.res_id) in related_actions
        )

        summary = {'total': len(visible), 'overdue': 0, 'today': 0, 'planned': 0}
        for activity in visible:
            if activity.date_deadline < today:
                summary['overdue'] += 1
            elif activity.date_deadline == today:
                summary['today'] += 1
            else:
                summary['planned'] += 1

        items = self._activity_items(visible[:6], today, related_actions)
        groups = self._activity_groups(visible)
        return {
            'summary': summary,
            'items': items,
            'groups': groups,
        }

    def _get_user_cards(self, company, today, open_activity_count=0):
        user = request.env.user
        cards = []

        activity_model = self._get_model('mail.activity')
        if activity_model is not None and self._has_read_access(activity_model):
            cards.append({
                'key': 'my_activities',
                'title': _('My Activities'),
                'value': open_activity_count,
                'subtitle': _('Open activities assigned to you'),
                'icon': 'event_note',
                'tone': 'blue',
                'action': {
                    'type': 'ir.actions.act_window',
                    'name': _('My Activities'),
                    'res_model': 'mail.activity',
                    'views': [[False, 'list'], [False, 'form']],
                    'view_mode': 'list,form',
                    'domain': [['user_id', '=', user.id], ['active', '=', True]],
                },
            })

        sale_order_model = self._get_model('sale.order')
        if sale_order_model is not None and self._has_read_access(sale_order_model):
            quotation_count = sale_order_model.search_count([
                ('company_id', '=', company.id),
                ('user_id', '=', user.id),
                ('state', 'in', ['draft', 'sent']),
            ])
            cards.append({
                'key': 'my_quotations',
                'title': _('My Quotations'),
                'value': quotation_count,
                'subtitle': _('Draft or sent quotations'),
                'icon': 'request_quote',
                'tone': 'sky',
                'action': {
                    'type': 'ir.actions.act_window',
                    'name': _('My Quotations'),
                    'res_model': 'sale.order',
                    'views': [[False, 'list'], [False, 'form']],
                    'view_mode': 'list,form',
                    'domain': [
                        ['company_id', '=', company.id],
                        ['user_id', '=', user.id],
                        ['state', 'in', ['draft', 'sent']],
                    ],
                },
            })

        lead_model = self._get_model('crm.lead')
        if lead_model is not None and self._has_read_access(lead_model):
            opportunity_count = lead_model.search_count([
                ('user_id', '=', user.id),
                ('type', '=', 'opportunity'),
                ('active', '=', True),
                ('probability', '<', 100),
            ])
            cards.append({
                'key': 'my_opportunities',
                'title': _('My Opportunities'),
                'value': opportunity_count,
                'subtitle': _('Open opportunities in your pipeline'),
                'icon': 'trending_up',
                'tone': 'violet',
                'action': {
                    'type': 'ir.actions.act_window',
                    'name': _('My Opportunities'),
                    'res_model': 'crm.lead',
                    'views': [[False, 'kanban'], [False, 'list'], [False, 'form']],
                    'view_mode': 'kanban,list,form',
                    'domain': [
                        ['user_id', '=', user.id],
                        ['type', '=', 'opportunity'],
                        ['active', '=', True],
                        ['probability', '<', 100],
                    ],
                },
            })

        task_model = self._get_model('project.task')
        if task_model is not None and self._has_read_access(task_model):
            next_week = today + timedelta(days=7)
            due_count = task_model.search_count([
                ('company_id', '=', company.id),
                ('user_ids', 'in', user.id),
                ('active', '=', True),
                ('date_deadline', '!=', False),
                ('date_deadline', '<=', next_week),
            ])
            cards.append({
                'key': 'my_tasks',
                'title': _('Tasks Due Soon'),
                'value': due_count,
                'subtitle': _('Tasks due within 7 days'),
                'icon': 'task_alt',
                'tone': 'indigo',
                'action': {
                    'type': 'ir.actions.act_window',
                    'name': _('Tasks Due Soon'),
                    'res_model': 'project.task',
                    'views': [[False, 'kanban'], [False, 'list'], [False, 'form']],
                    'view_mode': 'kanban,list,form',
                    'domain': [
                        ['company_id', '=', company.id],
                        ['user_ids', 'in', user.id],
                        ['active', '=', True],
                        ['date_deadline', '!=', False],
                        ['date_deadline', '<=', next_week],
                    ],
                },
            })

        return cards[:4]

    def _get_quick_actions(self, company):
        user = request.env.user
        actions = []

        sale_order_model = self._get_model('sale.order')
        if sale_order_model is not None and self._has_create_access(sale_order_model):
            actions.append({
                'key': 'create_quotation',
                'title': _('Create Quotation'),
                'subtitle': _('Start a new sales quotation'),
                'icon': 'request_quote',
                'tone': 'sky',
                'action': {
                    'type': 'ir.actions.act_window',
                    'name': _('New Quotation'),
                    'res_model': 'sale.order',
                    'views': [[False, 'form']],
                    'view_mode': 'form',
                    'target': 'current',
                    'context': {
                        'default_company_id': company.id,
                        'default_user_id': user.id,
                    },
                },
            })

        account_move_model = self._get_model('account.move')
        if account_move_model is not None and self._has_create_access(account_move_model):
            actions.append({
                'key': 'create_invoice',
                'title': _('Create Invoice'),
                'subtitle': _('Draft a customer invoice'),
                'icon': 'receipt_long',
                'tone': 'finance',
                'action': {
                    'type': 'ir.actions.act_window',
                    'name': _('New Customer Invoice'),
                    'res_model': 'account.move',
                    'views': [[False, 'form']],
                    'view_mode': 'form',
                    'target': 'current',
                    'context': {
                        'default_company_id': company.id,
                        'default_move_type': 'out_invoice',
                    },
                },
            })

        partner_model = self._get_model('res.partner')
        if partner_model is not None and self._has_create_access(partner_model):
            actions.append({
                'key': 'create_customer',
                'title': _('Add Customer'),
                'subtitle': _('Create a customer contact'),
                'icon': 'person_add',
                'tone': 'blue',
                'action': {
                    'type': 'ir.actions.act_window',
                    'name': _('New Customer'),
                    'res_model': 'res.partner',
                    'views': [[False, 'form']],
                    'view_mode': 'form',
                    'target': 'current',
                    'context': {
                        'default_company_id': company.id,
                        'default_customer_rank': 1,
                    },
                },
            })

        task_model = self._get_model('project.task')
        if task_model is not None and self._has_create_access(task_model):
            actions.append({
                'key': 'create_task',
                'title': _('Create Task'),
                'subtitle': _('Add a task for delivery'),
                'icon': 'task_alt',
                'tone': 'indigo',
                'action': {
                    'type': 'ir.actions.act_window',
                    'name': _('New Task'),
                    'res_model': 'project.task',
                    'views': [[False, 'form']],
                    'view_mode': 'form',
                    'target': 'current',
                    'context': {
                        'default_company_id': company.id,
                        'default_user_ids': [(6, 0, [user.id])],
                    },
                },
            })

        expense_model = self._get_model('hr.expense')
        if expense_model is not None and self._has_create_access(expense_model):
            employee = self._get_employee_for_user(user, company)
            actions.append({
                'key': 'log_expense',
                'title': _('Log Expense'),
                'subtitle': _('Submit a new expense line'),
                'icon': 'payments',
                'tone': 'violet',
                'action': {
                    'type': 'ir.actions.act_window',
                    'name': _('New Expense'),
                    'res_model': 'hr.expense',
                    'views': [[False, 'form']],
                    'view_mode': 'form',
                    'target': 'current',
                    'context': {
                        'default_company_id': company.id,
                        'default_employee_id': employee.id if employee else False,
                    },
                },
            })

        if actions:
            return actions[:6]
        legacy_actions = self._get_legacy_quick_actions(company)[:4]
        return [
            {
                'key': action['key'],
                'title': action['title'],
                'subtitle': action['subtitle'],
                'icon': action.get('icon', 'bolt'),
                'tone': action.get('tone', 'blue'),
                'action': action['action'],
            }
            for action in legacy_actions
        ]


    def _get_legacy_quick_actions(self, company):
        candidates = [
            {
                'key': 'customers',
                'title': _('Customers'),
                'subtitle': _('Open customer records'),
                'icon': 'groups',
                'tone': 'blue',
                'model': 'res.partner',
                'action': {
                    'type': 'ir.actions.act_window',
                    'name': _('Customers'),
                    'res_model': 'res.partner',
                    'views': [[False, 'list'], [False, 'form']],
                    'view_mode': 'list,form',
                    'domain': [['customer_rank', '>', 0]],
                },
            },
            {
                'key': 'quotations',
                'title': _('Quotations'),
                'subtitle': _('Draft and sent quotations'),
                'icon': 'request_quote',
                'tone': 'sky',
                'model': 'sale.order',
                'action': {
                    'type': 'ir.actions.act_window',
                    'name': _('Quotations'),
                    'res_model': 'sale.order',
                    'views': [[False, 'list'], [False, 'form']],
                    'view_mode': 'list,form',
                    'domain': [['company_id', '=', company.id], ['state', 'in', ['draft', 'sent']]],
                },
            },
            {
                'key': 'sales_orders',
                'title': _('Sales Orders'),
                'subtitle': _('Confirmed orders'),
                'icon': 'payments',
                'tone': 'blue',
                'model': 'sale.order',
                'action': {
                    'type': 'ir.actions.act_window',
                    'name': _('Sales Orders'),
                    'res_model': 'sale.order',
                    'views': [[False, 'list'], [False, 'form']],
                    'view_mode': 'list,form',
                    'domain': [['company_id', '=', company.id], ['state', '=', 'sale']],
                },
            },
            {
                'key': 'invoices',
                'title': _('Invoices'),
                'subtitle': _('Customer invoices'),
                'icon': 'receipt_long',
                'tone': 'finance',
                'model': 'account.move',
                'action': {
                    'type': 'ir.actions.act_window',
                    'name': _('Customer Invoices'),
                    'res_model': 'account.move',
                    'views': [[False, 'list'], [False, 'form']],
                    'view_mode': 'list,form',
                    'domain': [['company_id', '=', company.id], ['move_type', 'in', ['out_invoice', 'out_receipt']]],
                },
            },
            {
                'key': 'products',
                'title': _('Products'),
                'subtitle': _('Review product catalog'),
                'icon': 'inventory_2',
                'tone': 'indigo',
                'model': 'product.template',
                'action': {
                    'type': 'ir.actions.act_window',
                    'name': _('Products'),
                    'res_model': 'product.template',
                    'views': [[False, 'list'], [False, 'form']],
                    'view_mode': 'list,form',
                },
            },
            {
                'key': 'projects',
                'title': _('Projects'),
                'subtitle': _('Continue active projects'),
                'icon': 'folder_open',
                'tone': 'violet',
                'model': 'project.project',
                'action': {
                    'type': 'ir.actions.act_window',
                    'name': _('Projects'),
                    'res_model': 'project.project',
                    'views': [[False, 'kanban'], [False, 'list'], [False, 'form']],
                    'view_mode': 'kanban,list,form',
                },
            },
            {
                'key': 'employees',
                'title': _('Employees'),
                'subtitle': _('Open employee directory'),
                'icon': 'badge',
                'tone': 'cyan',
                'model': 'hr.employee',
                'action': {
                    'type': 'ir.actions.act_window',
                    'name': _('Employees'),
                    'res_model': 'hr.employee',
                    'views': [[False, 'kanban'], [False, 'list'], [False, 'form']],
                    'view_mode': 'kanban,list,form',
                },
            },
            {
                'key': 'vendors',
                'title': _('Vendors'),
                'subtitle': _('Manage suppliers'),
                'icon': 'local_shipping',
                'tone': 'teal',
                'model': 'res.partner',
                'action': {
                    'type': 'ir.actions.act_window',
                    'name': _('Vendors'),
                    'res_model': 'res.partner',
                    'views': [[False, 'list'], [False, 'form']],
                    'view_mode': 'list,form',
                    'domain': [['supplier_rank', '>', 0]],
                },
            },
        ]

        actions = []
        for candidate in candidates:
            model = self._get_model(candidate['model'])
            if model is None or not self._has_read_access(model):
                continue
            actions.append(candidate)
        return actions[:8]


    def _selection_label(self, record, field_name):
        """Human-readable label for a selection value (safe for dynamic selection defs)."""
        field = record._fields.get(field_name)
        if not field or getattr(field, 'type', None) != 'selection':
            return ''
        try:
            return (field.convert_to_export(record[field_name], record) or '').strip()
        except Exception:
            val = record[field_name]
            return str(val) if val is not False and val is not None else ''

    def _recent_list_action(self, title, res_model, domain):
        action = {
            'type': 'ir.actions.act_window',
            'name': str(title),
            'res_model': res_model,
            'views': [[False, 'list'], [False, 'kanban'], [False, 'form']],
            'view_mode': 'list,kanban,form',
            'target': 'current',
        }
        if domain is not None:
            action['domain'] = domain
        return action

    def _get_recent_document_groups(self, company):
        """Recent documents grouped by main apps (sales, purchase, stock, …)."""
        company_ids = list(request.env.companies.ids) or [company.id]
        company_clause = ['|', ('company_id', '=', False), ('company_id', 'in', company_ids)]

        def scoped(*extra_domain):
            return list(company_clause) + list(extra_domain)

        groups = []

        def append_group(key, label, icon, tone, fa_icon, res_model, list_domain, records, build_item):
            Model = self._get_model(res_model)
            if Model is None or not self._has_read_access(Model):
                return
            items = []
            for rec in records:
                item = build_item(rec)
                item['key'] = f'{res_model}_{rec.id}'
                item['action'] = self._record_form_action(rec)
                items.append(item)
            groups.append({
                'key': key,
                'label': str(label),
                'icon': icon,
                'tone': tone,
                'fa_icon': fa_icon,
                'list_action': self._recent_list_action(label, res_model, list_domain),
                'items': items,
            })

        sale_model = self._get_model('sale.order')
        if sale_model is not None and self._has_read_access(sale_model):
            sale_domain = scoped(('state', '!=', 'cancel'))
            orders = sale_model.search(
                sale_domain,
                order='write_date desc, id desc',
                limit=5,
            )

            def sale_item(order):
                partner = order.partner_id.display_name if order.partner_id else ''
                state = self._selection_label(order, 'state')
                subtitle = ' · '.join([p for p in (partner, state) if p])
                return {'title': order.name, 'subtitle': subtitle or _('Sales order')}

            append_group(
                'sales', _('Sales'), 'receipt_long', 'sky', 'fa-shopping-cart', 'sale.order',
                sale_domain,
                orders, sale_item,
            )

        po_model = self._get_model('purchase.order')
        if po_model is not None and self._has_read_access(po_model):
            po_domain = scoped(('state', '!=', 'cancel'))
            pos = po_model.search(
                po_domain,
                order='write_date desc, id desc',
                limit=5,
            )

            def po_item(po):
                partner = po.partner_id.display_name if po.partner_id else ''
                state = self._selection_label(po, 'state')
                subtitle = ' · '.join([p for p in (partner, state) if p])
                return {'title': po.name, 'subtitle': subtitle or _('Purchase order')}

            append_group(
                'purchase', _('Purchase'), 'shopping_bag', 'teal', 'fa-shopping-basket', 'purchase.order',
                po_domain,
                pos, po_item,
            )

        picking_model = self._get_model('stock.picking')
        if picking_model is not None and self._has_read_access(picking_model):
            pick_domain = scoped(('state', 'not in', ['done', 'cancel']))
            pickings = picking_model.search(
                pick_domain,
                order='write_date desc, id desc',
                limit=5,
            )

            def pick_item(pick):
                ptype = pick.picking_type_id.display_name if pick.picking_type_id else ''
                state = self._selection_label(pick, 'state')
                subtitle = ' · '.join([p for p in (ptype, state) if p])
                return {'title': pick.name, 'subtitle': subtitle or _('Transfer')}

            append_group(
                'inventory', _('Inventory'), 'local_shipping', 'indigo', 'fa-truck', 'stock.picking',
                pick_domain,
                pickings, pick_item,
            )

        move_model = self._get_model('account.move')
        if move_model is not None and self._has_read_access(move_model):
            move_domain = scoped(
                ('state', '!=', 'cancel'),
                ('move_type', 'in', ['out_invoice', 'out_refund', 'in_invoice', 'in_refund']),
            )
            moves = move_model.search(
                move_domain,
                order='write_date desc, id desc',
                limit=5,
            )

            def move_item(move):
                partner = move.partner_id.display_name if move.partner_id else ''
                state = self._selection_label(move, 'state')
                subtitle = ' · '.join([p for p in (partner, state) if p])
                return {
                    'title': move.name or move.ref or move.display_name,
                    'subtitle': subtitle or _('Accounting entry'),
                }

            append_group(
                'invoicing', _('Invoicing'), 'payments', 'violet', 'fa-file-text', 'account.move',
                move_domain,
                moves, move_item,
            )

        lead_model = self._get_model('crm.lead')
        if lead_model is not None and self._has_read_access(lead_model):
            lead_domain = [('active', '=', True)] + company_clause
            leads = lead_model.search(
                lead_domain,
                order='write_date desc, id desc',
                limit=5,
            )

            def lead_item(lead):
                partner = lead.partner_id.display_name if lead.partner_id else ''
                stage = lead.stage_id.display_name if lead.stage_id else ''
                subtitle = ' · '.join([p for p in (partner, stage) if p])
                return {'title': lead.name, 'subtitle': subtitle or _('Lead / Opportunity')}

            append_group(
                'crm', _('CRM'), 'trending_up', 'orange', 'fa-address-book-o', 'crm.lead',
                lead_domain,
                leads, lead_item,
            )

        task_model = self._get_model('project.task')
        if task_model is not None and self._has_read_access(task_model):
            task_domain = scoped(('active', '=', True))
            tasks = task_model.search(
                task_domain,
                order='write_date desc, id desc',
                limit=5,
            )

            def task_item(task):
                project = task.project_id.display_name if task.project_id else ''
                state = self._selection_label(task, 'state') if 'state' in task._fields else ''
                subtitle = ' · '.join([p for p in (project, state) if p])
                return {'title': task.display_name, 'subtitle': subtitle or _('Task')}

            append_group(
                'projects', _('Projects'), 'task_alt', 'cyan', 'fa-tasks', 'project.task',
                task_domain,
                tasks, task_item,
            )

        return groups

    def _activity_items(self, activities, today, related_actions):
        items = []
        for activity in activities:
            note = (html2plaintext(activity.note or '') or '').strip()
            note = ' '.join(note.split())
            items.append({
                'id': activity.id,
                'title': activity.summary or activity.activity_type_id.name or activity.res_name,
                'description': note or activity.res_name or activity.res_model,
                'meta': self._format_deadline_label(activity.date_deadline, today),
                'state': activity.state,
                'icon': activity.icon or 'fa-clock-o',
                'action': related_actions.get((activity.res_model, activity.res_id), False),
            })
        return items

    def _activity_groups(self, activities):
        activities_by_model = {}
        for activity in activities:
            model_records = activities_by_model.setdefault(activity.res_model, {})
            model_records.setdefault(activity.res_id, []).append(activity)

        groups = []
        for model_name, record_activities in activities_by_model.items():
            model = self._get_model(model_name)
            if model is None:
                continue
            counts = {'overdue_count': 0, 'today_count': 0, 'planned_count': 0}
            for grouped_activities in record_activities.values():
                states = {activity.state for activity in grouped_activities}
                if 'overdue' in states:
                    counts['overdue_count'] += 1
                elif 'today' in states:
                    counts['today_count'] += 1
                else:
                    counts['planned_count'] += 1
            first_activity = next(iter(record_activities.values()))[0]
            module = model._original_module
            groups.append({
                'id': first_activity.res_model_id.id,
                'name': first_activity.res_model_id.name,
                'model': model_name,
                'type': 'activity',
                'icon': module and modules.module.get_module_icon(module),
                'domain': [('active', 'in', [True, False])] if 'active' in model._fields else [],
                'total_count': len(record_activities),
                **counts,
                'view_type': getattr(model, '_systray_view', 'list'),
            })
        return sorted(groups, key=lambda group: group['total_count'], reverse=True)



    def _get_activities(self, today, team=False):
        activity_model = request.env['mail.activity']
        if not self._has_read_access(activity_model):
            return []

        domain = [('active', '=', True)]
        if team:
            domain.append(('user_id', '!=', False))
        else:
            domain.append(('user_id', '=', request.env.user.id))
        activities = activity_model.search(domain, order='date_deadline asc, id asc', limit=8 if team else 6)
        related_actions = self._get_related_record_actions(activities)
        return self._activity_items(activities, today, related_actions)

    def _compute_delta(self, current, previous):
        if not previous:
            return False
        return round(((current - previous) / abs(previous)) * 100, 1)

    def _format_deadline_label(self, deadline, today):
        if not deadline:
            return _('No deadline')
        if deadline < today:
            days = (today - deadline).days
            return _('Overdue by %(days)s day(s)', days=days)
        if deadline == today:
            return _('Due today')
        if deadline == today + timedelta(days=1):
            return _('Due tomorrow')
        return _('Due in %(days)s day(s)', days=(deadline - today).days)

    def _record_form_action(self, record, name=None):
        return {
            'type': 'ir.actions.act_window',
            'name': str(name or record.display_name),
            'res_model': record._name,
            'res_id': record.id,
            'views': [[False, 'form']],
            'view_mode': 'form',
            'target': 'current',
        }

    def _get_related_record_actions(self, activities):
        """Resolve readable activity targets in one query per target model."""
        ids_by_model = {}
        for activity in activities:
            if activity.res_model and activity.res_id:
                ids_by_model.setdefault(activity.res_model, set()).add(activity.res_id)

        readable_ids_by_model = {}
        for model_name, record_ids in ids_by_model.items():
            model = self._get_model(model_name)
            if model is None or not self._has_read_access(model):
                continue
            readable_ids_by_model[model_name] = set(
                model.with_context(active_test=False).search(
                    [('id', 'in', list(record_ids))],
                    limit=len(record_ids),
                ).ids
            )

        actions = {}
        for activity in activities:
            if activity.res_id not in readable_ids_by_model.get(activity.res_model, set()):
                continue
            actions[(activity.res_model, activity.res_id)] = {
                'type': 'ir.actions.act_window',
                'name': activity.res_name or activity.summary or _('Open Record'),
                'res_model': activity.res_model,
                'res_id': activity.res_id,
                'views': [[False, 'form']],
                'view_mode': 'form',
                'target': 'current',
            }
        return actions

    def _has_read_access(self, model):
        """Empty recordsets are falsy in Odoo; still use them for model-level ACL checks."""
        try:
            if model is None:
                return False
            return model.has_access('read')
        except Exception:
            return False

    def _get_model(self, model_name):
        try:
            return request.env[model_name]
        except KeyError:
            return None

    def _show_finance_metrics(self):
        user = request.env.user
        return (
            user.has_group('account.group_account_user')
            or user.has_group('sale.group_sale_manager')
        )

    def _get_employee_for_user(self, user, company):
        employee_model = self._get_model('hr.employee')
        if employee_model is None or not self._has_read_access(employee_model):
            return False
        return employee_model.search([
            ('user_id', '=', user.id),
            ('company_id', '=', company.id),
        ], limit=1)

    def _has_create_access(self, model):
        try:
            if model is None:
                return False
            return model.has_access('create')
        except Exception:
            return False
