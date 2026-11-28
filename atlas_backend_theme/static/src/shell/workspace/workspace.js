/** @odoo-module **/

import { rpc } from "@web/core/network/rpc";
import { registry } from "@web/core/registry";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";
import { useService } from "@web/core/utils/hooks";
import { formatMonetary } from "@web/views/fields/formatters";
import { _t } from "@web/core/l10n/translation";
import { user } from "@web/core/user";
import { Domain } from "@web/core/domain";
import { Component, onWillStart, onWillUnmount, useEffect, proxy, signal, useProps } from "@odoo/owl";
import { loadBundle } from "@web/core/assets";

const WORKSPACE_ICON_CLASSES = {
    badge: "fa-id-badge",
    bolt: "fa-bolt",
    event_note: "fa-calendar-check-o",
    folder_open: "fa-folder-open",
    groups: "fa-users",
    inventory_2: "fa-cubes",
    local_shipping: "fa-truck",
    payments: "fa-money",
    person_add: "fa-user-plus",
    receipt_long: "fa-file-text-o",
    request_quote: "fa-file-text-o",
    task_alt: "fa-tasks",
    trending_up: "fa-line-chart",
};

export class AtlasWorkspace extends Component {
    static template = "atlas_backend_theme.workspace.AtlasWorkspace";
    props = useProps(standardActionServiceProps);

    setup() {
        this.commandService = useService("command");
        this.actionService = useService("action");
        this.notification = useService("notification");
        this.state = proxy({
            loading: true,
            data: {
                currency_id: false,
                summary: {
                    title: _t("Monthly Revenue"),
                    subtitle: "",
                    amount: 0,
                    delta_pct: false,
                    labels: [],
                    series: [],
                    action: false,
                },
                show_finance: true,
                quick_actions: [],
                user_cards: [],
                activity_summary: {
                    total: 0,
                    overdue: 0,
                    today: 0,
                    planned: 0,
                },
                recent_document_groups: [],
                activities: [],
                team_activities: null,
                activity_groups: [],
                discuss_chat_preview: [],
                discuss_chat_preview_total: 0,
            },
            activityScope: "my",
        });
        this.env.config.setDisplayName(this.props.action?.name || _t("Workspace"));
        this.atlasActivityChartDoughnutRef = signal.ref();
        this.atlasActivityChartBarRef = signal.ref();
        this._atlasActivityChartInstances = null;

        onWillStart(async () => {
            await this.loadWorkspaceData();
        });

        useEffect(
            () => {
                if (this.state.loading) {
                    this._destroyAtlasActivityCharts();
                    return () => this._destroyAtlasActivityCharts();
                }
                const run = () => {
                    if (!window.Chart) {
                        return;
                    }
                    this._renderAtlasActivityCharts();
                };
                queueMicrotask(run);
                return () => this._destroyAtlasActivityCharts();
            },
            () => [
                this.state.loading,
                this.state.data.activity_summary?.total,
                this.state.data.activity_summary?.overdue,
                this.state.data.activity_summary?.today,
                this.state.data.activity_summary?.planned,
            ]
        );

        onWillUnmount(() => this._destroyAtlasActivityCharts());
    }

    get display() {
        return {
            controlPanel: false,
        };
    }

    get quickActions() {
        return this.state.data.quick_actions || [];
    }

    get userCards() {
        return this.state.data.user_cards || [];
    }

    get summary() {
        return this.state.data.summary;
    }

    get showFinance() {
        return this.state.data.show_finance !== false;
    }

    get activitySummary() {
        return this.state.data.activity_summary;
    }

    get activities() {
        return this.state.data.activities || [];
    }

    get teamActivities() {
        return this.state.data.team_activities || [];
    }

    get activeActivities() {
        return this.state.activityScope === "team" ? this.teamActivities : this.activities;
    }

    /** Sidebar Team / My activities: fixed row count; scroll inside shell if more. */
    get activeActivitiesDashboard() {
        return this.activeActivities.slice(0, 6);
    }

    get activityGroupsEmptyMessage() {
        return _t("Congratulations, you're done with your activities.");
    }

    get teamActivityEmptyMessage() {
        return _t("No open activities were found for your user.");
    }

    get activityGroups() {
        return this.state.data.activity_groups || [];
    }

    /** First rows only so the “By document type” card stays aligned with My Work. */
    get activityGroupsDashboard() {
        return this.activityGroups.slice(0, 3);
    }

    get recentDocumentGroups() {
        return this.state.data.recent_document_groups || [];
    }

    get discussChatPreview() {
        return this.state.data.discuss_chat_preview || [];
    }

    get discussChatSectionTitle() {
        return _t("Chats");
    }

    get discussChatSectionSubtitle() {
        return _t("Preview");
    }

    get discussOpenDiscussLabel() {
        return _t("Open Discuss");
    }

    get discussChatPreviewTotal() {
        const raw = this.state.data.discuss_chat_preview_total;
        if (typeof raw === "number" && raw >= 0) {
            return raw;
        }
        return (this.state.data.discuss_chat_preview || []).length;
    }

    get discussChatPreviewMore() {
        return Math.max(0, this.discussChatPreviewTotal - this.discussChatPreview.length);
    }

    get discussChatSeeAllHint() {
        const more = this.discussChatPreviewMore;
        if (more > 0) {
            return _t("%s more in Discuss. Open Discuss to see them all.", more);
        }
        return "";
    }

    get discussChatEmptyText() {
        return _t("No recent chat messages. Open Discuss to catch up.");
    }

    get activityDonutTitle() {
        return _t("Activities");
    }

    get activityDonutPanelSubtitle() {
        return _t("Open by status");
    }

    get activityDonutOpenTitle() {
        return _t("View all activities");
    }

    get activityChartSummary() {
        const s = this.activitySummary;
        const other = Math.max(
            0,
            (s.total || 0) - (s.overdue || 0) - (s.today || 0) - (s.planned || 0)
        );
        return _t(
            "Open activities: %s late, %s due today, %s planned, %s other.",
            s.overdue || 0,
            s.today || 0,
            s.planned || 0,
            other
        );
    }

    get activityDonutSlices() {
        const s = this.activitySummary;
        const overdue = s.overdue || 0;
        const today = s.today || 0;
        const planned = s.planned || 0;
        const total = s.total || 0;
        const accounted = overdue + today + planned;
        const other = Math.max(0, total - accounted);
        const raw = [
            { key: "overdue", label: _t("Late"), count: overdue, color: "#dc2626" },
            { key: "today", label: _t("Today"), count: today, color: "#d97706" },
            { key: "planned", label: _t("Planned"), count: planned, color: "#6366f1" },
            { key: "other", label: _t("Other"), count: other, color: "#94a3b8" },
        ].filter((x) => x.count > 0);
        const sum = raw.reduce((n, x) => n + x.count, 0);
        if (!sum) {
            return [{ key: "empty", label: _t("None"), count: 0, pct: 100, color: "#e2e8f0" }];
        }
        return raw.map((x) => ({
            ...x,
            pct: Math.round((x.count / sum) * 10000) / 100,
        }));
    }

    _getActivityChartJsSeries() {
        const slices = this.activityDonutSlices.filter((sl) => sl.key !== "empty");
        if (!slices.length) {
            return {
                labels: [_t("None")],
                data: [1],
                colors: ["#e2e8f0"],
                isPlaceholder: true,
            };
        }
        return {
            labels: slices.map((s) => s.label),
            data: slices.map((s) => s.count),
            colors: slices.map((s) => s.color),
            isPlaceholder: false,
        };
    }

    _destroyAtlasActivityCharts() {
        if (!this._atlasActivityChartInstances) {
            return;
        }
        for (const ch of Object.values(this._atlasActivityChartInstances)) {
            try {
                ch.destroy();
            } catch {
                // ignore
            }
        }
        this._atlasActivityChartInstances = null;
    }

    _activityChartClickHandler() {
        this.openMyActivitiesFromDashboard();
    }

    _renderAtlasActivityCharts() {
        this._destroyAtlasActivityCharts();
        const Chart = window.Chart;
        const elD = this.atlasActivityChartDoughnutRef();
        const elB = this.atlasActivityChartBarRef();
        if (!Chart || !elD || !elB) {
            return;
        }
        const { labels, data, colors } = this._getActivityChartJsSeries();
        const onClick = () => this._activityChartClickHandler();
        const legendSmall = {
            display: true,
            position: "bottom",
            labels: {
                boxWidth: 10,
                padding: 8,
                font: { size: 10, weight: "600" },
                color: "#64748b",
            },
        };
        const tooltipOpts = {
            enabled: true,
            callbacks: {
                label: (ctx) => {
                    const v = ctx.raw;
                    const label = ctx.label || "";
                    return `${label}: ${v}`;
                },
            },
        };

        const doughnut = new Chart(elD, {
            type: "doughnut",
            data: {
                labels,
                datasets: [
                    {
                        data,
                        backgroundColor: colors,
                        borderWidth: 0,
                        hoverOffset: 4,
                    },
                ],
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: "58%",
                onClick,
                plugins: {
                    legend: { ...legendSmall, display: labels.length <= 4 },
                    tooltip: tooltipOpts,
                },
            },
        });

        const bar = new Chart(elB, {
            type: "bar",
            data: {
                labels,
                datasets: [
                    {
                        label: _t("Open"),
                        data,
                        backgroundColor: colors,
                        borderRadius: 6,
                        borderSkipped: false,
                    },
                ],
            },
            options: {
                indexAxis: "y",
                responsive: true,
                maintainAspectRatio: false,
                onClick,
                plugins: {
                    legend: { display: false },
                    tooltip: tooltipOpts,
                },
                scales: {
                    x: {
                        beginAtZero: true,
                        ticks: { precision: 0, font: { size: 10 } },
                        grid: { color: "rgba(148, 163, 184, 0.25)" },
                    },
                    y: {
                        ticks: { font: { size: 10, weight: "600" } },
                        grid: { display: false },
                    },
                },
            },
        });

        this._atlasActivityChartInstances = { doughnut, bar };
    }

    get revenueBars() {
        const values = this.summary.series?.length ? this.summary.series : [0];
        const maxValue = Math.max(...values, 0);
        const labels = this.summary.labels?.length
            ? this.summary.labels
            : [_t("Jan"), _t("Feb"), _t("Mar"), _t("Apr"), _t("May"), _t("Jun"), _t("Jul")];
        return values.map((value, index) => ({
            key: labels[index] || `${index + 1}`,
            label: labels[index] || `${index + 1}`,
            height: maxValue > 0 ? Math.max(22, Math.round((Math.max(value, 0) / maxValue) * 100)) : 22,
            isCurrent: index === values.length - 1,
        }));
    }

    get revenueChartSummary() {
        const details = this.revenueBars
            .map((bar, index) => `${bar.label}: ${this.formatMoney(this.summary.series?.[index] || 0)}`)
            .join(", ");
        return _t("Revenue chart. %s", details);
    }

    get workspaceInsightMixTitle() {
        return _t("Activity & recent load");
    }

    get workspaceInsightFinanceTitle() {
        return _t("Revenue trend");
    }

    get workspaceInsightMixBars() {
        const s = this.activitySummary;
        const overdue = s.overdue || 0;
        const today = s.today || 0;
        const planned = s.planned || 0;
        const recentCount = this.recentDocumentGroups.reduce(
            (n, g) => n + (g.items?.length || 0),
            0
        );
        const segments = [
            { key: "overdue", label: _t("Overdue"), value: overdue, barClass: "is-overdue" },
            { key: "today", label: _t("Due today"), value: today, barClass: "is-today" },
            { key: "planned", label: _t("Planned"), value: planned, barClass: "is-planned" },
            { key: "recent", label: _t("Recent rows"), value: recentCount, barClass: "is-recent" },
        ];
        const max = Math.max(...segments.map((x) => x.value), 1);
        return segments.map((seg) => ({
            ...seg,
            heightPct:
                seg.value === 0 ? 10 : Math.max(22, Math.round((Math.min(seg.value, max) / max) * 100)),
        }));
    }

    get workspaceInsightFinanceBars() {
        const bars = this.revenueBars;
        if (!bars.length) {
            return [];
        }
        return bars.slice(-6);
    }

    get workspaceInsightCaption() {
        const openActivities = this.activitySummary.total || 0;
        const dueToday = this.activitySummary.today || 0;
        const overdue = this.activitySummary.overdue || 0;
        const recentCount = this.recentDocumentGroups.reduce(
            (n, g) => n + (g.items?.length || 0),
            0
        );
        if (overdue) {
            return _t("%s overdue · %s recent rows shown", overdue, recentCount);
        }
        if (dueToday) {
            return _t("%s due today · %s recent rows", dueToday, recentCount);
        }
        return _t("%s open activities · %s recent rows", openActivities, recentCount);
    }

    async loadWorkspaceData() {
        this.state.loading = true;
        try {
            const [data, discussPreview] = await Promise.all([
                rpc("/atlas_backend_theme/workspace/data", {}),
                rpc("/atlas_backend_theme/workspace/discuss_preview", {}),
                loadBundle("web.chartjs_lib"),
            ]);
            this.state.data = {
                ...data,
                discuss_chat_preview: discussPreview.rows || [],
                discuss_chat_preview_total: discussPreview.total || 0,
                team_activities: null,
            };
        } catch (error) {
            this.notification.add(error?.message || _t("Workspace data could not be loaded."), {
                type: "danger",
            });
        } finally {
            this.state.loading = false;
        }
    }

    _availableActivityViews() {
        return [
            [false, "kanban"],
            [false, "list"],
            [false, "form"],
            [false, "activity"],
        ];
    }

    openActivityGroup(group, filter = "all") {
        const context = { force_search_count: 1 };
        if (group.model === "mail.activity") {
            this.actionService.doAction("mail.mail_activity_without_access_action", {
                additionalContext: {
                    active_ids: group.activity_ids,
                    active_model: "mail.activity",
                },
            });
            return;
        }
        if (filter === "all") {
            context.search_default_activities_overdue = 1;
            context.search_default_activities_today = 1;
        } else if (filter === "overdue") {
            context.search_default_activities_overdue = 1;
        } else if (filter === "today") {
            context.search_default_activities_today = 1;
        } else if (filter === "upcoming_all") {
            context.search_default_activities_upcoming_all = 1;
        }

        let domain = [["activity_user_id", "=", user.userId]];
        if (group.domain) {
            domain = Domain.and([domain, group.domain]).toList();
        }
        const views = this._availableActivityViews();
        this._executeActivityWindowAction(group, domain, views, context);
    }

    _executeActivityWindowAction(group, domain, views, context) {
        this.actionService.doAction(
            {
                context,
                domain,
                name: group.name,
                res_model: group.model,
                search_view_id: [false],
                type: "ir.actions.act_window",
                views,
            },
            {
                clearBreadcrumbs: true,
                viewType: group.view_type,
            }
        );
    }

    openMyActivitiesFromDashboard(filter) {
        const additionalContext = {};
        if (filter === "overdue") {
            additionalContext.search_default_activities_overdue = 1;
        } else if (filter === "today") {
            additionalContext.search_default_activities_today = 1;
        } else if (filter === "upcoming_all") {
            additionalContext.search_default_activities_upcoming_all = 1;
        }
        const opts = { clearBreadcrumbs: true };
        if (Object.keys(additionalContext).length) {
            opts.additionalContext = additionalContext;
        }
        this.actionService.doAction("mail.mail_activity_action_my", opts);
    }

    openDiscussChatPreview(row) {
        if (row?.action) {
            this.actionService.doAction(row.action);
        }
    }

    openDiscussApp() {
        this.actionService.doAction("mail.action_discuss", { clearBreadcrumbs: true });
    }

    openAction(action) {
        if (action) {
            this.actionService.doAction(action);
        }
    }

    openCommandPalette() {
        if (this.commandService) {
            this.commandService.openMainPalette();
        }
    }

    async setActivityScope(scope) {
        const nextScope = scope === "team" ? "team" : "my";
        this.state.activityScope = nextScope;
        if (nextScope === "team" && this.state.data.team_activities === null) {
            try {
                this.state.data.team_activities = await rpc(
                    "/atlas_backend_theme/workspace/team_activities",
                    {}
                );
            } catch (error) {
                this.state.data.team_activities = [];
                this.notification.add(error?.message || _t("Team activities could not be loaded."), {
                    type: "danger",
                });
            }
        }
    }

    formatMoney(amount) {
        return formatMonetary(amount || 0, { currencyId: this.state.data.currency_id });
    }

    formatDelta(value) {
        if (value === false || value === null || value === undefined) {
            return _t("No comparison");
        }
        const sign = value > 0 ? "+" : "";
        return `${sign}${value.toFixed(1)}%`;
    }

    workspaceIconClass(icon) {
        return WORKSPACE_ICON_CLASSES[icon] || "fa-circle-o";
    }
}

registry.category("actions").add("atlas_backend_theme.workspace", AtlasWorkspace);
