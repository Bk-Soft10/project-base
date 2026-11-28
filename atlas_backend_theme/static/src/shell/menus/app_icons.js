/** @odoo-module **/

/**
 * Root HR apps (web_icon menus): same pattern as CRM / Sales — Font Awesome + data-tone
 * so shell SCSS tints them with the selected theme palette.
 */
const HR_ROOT_APP_ICONS = {
    hr: { symbol: "diversity_3", tone: "indigo" },
    hr_attendance: { symbol: "how_to_reg", tone: "teal" },
    hr_holidays: { symbol: "event_available", tone: "sky" },
    hr_expense: { symbol: "receipt_long", tone: "violet" },
    hr_recruitment: { symbol: "person_add", tone: "cyan" },
    hr_timesheet: { symbol: "schedule", tone: "blue" },
};

const CORE_APP_ICONS = {
    account: { symbol: "account_balance", tone: "finance" },
    apps: { symbol: "apps", tone: "indigo" },
    calendar: { symbol: "calendar_month", tone: "sky" },
    contacts: { symbol: "contacts", tone: "teal" },
    crm: { symbol: "groups", tone: "indigo" },
    dashboard: { symbol: "dashboard", tone: "blue" },
    discuss: { symbol: "chat_bubble", tone: "violet" },
    documents: { symbol: "description", tone: "blue" },
    employees: { symbol: "badge", tone: "cyan" },
    expenses: { symbol: "receipt_long", tone: "violet" },
    hr: { symbol: "groups_2", tone: "cyan" },
    inventory: { symbol: "inventory_2", tone: "indigo" },
    knowledge: { symbol: "menu_book", tone: "violet" },
    link_tracker: { symbol: "link", tone: "sky" },
    manufacturing: { symbol: "factory", tone: "slate" },
    marketing: { symbol: "campaign", tone: "sky" },
    point_of_sale: { symbol: "point_of_sale", tone: "blue" },
    project: { symbol: "task", tone: "blue" },
    purchase: { symbol: "shopping_cart", tone: "teal" },
    sales: { symbol: "payments", tone: "blue" },
    settings: { symbol: "settings", tone: "slate" },
    time_off: { symbol: "event_available", tone: "sky" },
    timesheets: { symbol: "schedule", tone: "sky" },
    website: { symbol: "language", tone: "blue" },
    workspace: { symbol: "workspaces", tone: "blue" },
};

const CORE_MODULE_ICONS = {
    account: "account",
    base: "settings",
    calendar: "calendar",
    contacts: "contacts",
    crm: "crm",
    discuss: "discuss",
    documents: "documents",
    hr_expense: "expenses",
    hr_holidays: "time_off",
    hr: "hr",
    hr_attendance: "employees",
    hr_timesheet: "timesheets",
    knowledge: "knowledge",
    mail: "discuss",
    mrp: "manufacturing",
    point_of_sale: "point_of_sale",
    project: "project",
    purchase: "purchase",
    sale: "sales",
    sale_management: "sales",
    stock: "inventory",
    spreadsheet_dashboard: "dashboard",
    timesheet_grid: "timesheets",
    utm: "link_tracker",
    web: "apps",
    website: "website",
    website_links: "link_tracker",
    website_sale: "website",
    atlas_backend_theme: "workspace",
};

const FONT_AWESOME_ICONS = {
    account_balance: "fa-university",
    apps: "fa-th",
    badge: "fa-id-badge",
    calendar_month: "fa-calendar",
    campaign: "fa-bullhorn",
    chat_bubble: "fa-comments",
    contacts: "fa-address-book-o",
    dashboard: "fa-dashboard",
    description: "fa-file-text-o",
    diversity_3: "fa-users",
    event_available: "fa-calendar-check-o",
    factory: "fa-industry",
    groups: "fa-users",
    groups_2: "fa-users",
    how_to_reg: "fa-user-plus",
    inventory_2: "fa-cubes",
    language: "fa-globe",
    link: "fa-link",
    menu_book: "fa-book",
    payments: "fa-money",
    person_add: "fa-user-plus",
    point_of_sale: "fa-shopping-basket",
    receipt_long: "fa-file-text-o",
    schedule: "fa-clock-o",
    settings: "fa-cog",
    shopping_cart: "fa-shopping-cart",
    task: "fa-tasks",
    workspaces: "fa-th-large",
};

function getModuleName(xmlid = "") {
    return xmlid.includes(".") ? xmlid.split(".")[0] : "";
}

function slugify(value = "") {
    return value
        .toLowerCase()
        .replace(/&/g, " and ")
        .replace(/[^a-z0-9]+/g, "_")
        .replace(/^_+|_+$/g, "");
}

export function getAtlasAppIcon(app) {
    const xmlid = app.xmlid || "";
    const module = getModuleName(xmlid);
    const hrRoot = HR_ROOT_APP_ICONS[module];
    if (hrRoot) {
        return {
            fa: FONT_AWESOME_ICONS[hrRoot.symbol],
            tone: hrRoot.tone,
            key: module,
        };
    }

    const labelSlug = slugify(app.label);
    const iconKey = CORE_APP_ICONS[labelSlug]
        ? labelSlug
        : (CORE_MODULE_ICONS[module] || null);
    if (!iconKey) {
        return false;
    }
    return {
        fa: FONT_AWESOME_ICONS[CORE_APP_ICONS[iconKey].symbol],
        tone: CORE_APP_ICONS[iconKey].tone,
        key: iconKey,
    };
}
