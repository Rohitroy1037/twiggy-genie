
"use client";

import { useEffect, useState } from "react";

const API =
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

const CITIES = [
  "Bengaluru",
  "Mumbai",
  "Delhi",
  "Hyderabad",
  "Chennai",
  "Pune",
];

const ALLERGENS = [
  "peanut",
  "tree_nut",
  "dairy",
  "gluten",
  "soy",
  "egg",
  "shellfish",
];

const DIETS = ["veg", "jain", "eggetarian", "nonveg"];

const NEXT = {
  PLACED: "ACCEPTED",
  ACCEPTED: "PREPARING",
  PREPARING: "OUT_FOR_DELIVERY",
  OUT_FOR_DELIVERY: "DELIVERED",
};

const START = {
  token: "",
  session: null,
  messages: [],
  orders: [],
};

const FOOD_IMAGES = {
  dosa: "https://images.unsplash.com/photo-1589301760014-d929f3979dbc?w=800&auto=format&fit=crop",
  biryani: "https://images.unsplash.com/photo-1563379091339-03246963d96c?w=800&auto=format&fit=crop",
  pizza: "https://images.unsplash.com/photo-1579751626657-72bc17010498?w=800&auto=format&fit=crop",
  burger: "https://images.unsplash.com/photo-1568901346375-23c9450c58cd?w=800&auto=format&fit=crop",
  noodles: "https://images.unsplash.com/photo-1569718212165-3a8278d5f624?w=800&auto=format&fit=crop",
  paneer: "https://images.unsplash.com/photo-1631452180519-c014fe946bc7?w=800&auto=format&fit=crop",
  chicken: "https://images.unsplash.com/photo-1532550907401-a500c9a57435?w=800&auto=format&fit=crop",
  dessert: "https://images.unsplash.com/photo-1563805042-7684c019e1cb?w=800&auto=format&fit=crop",
  sandwich: "https://images.unsplash.com/photo-1528735602780-2552fd46c7af?w=800&auto=format&fit=crop",
  rice: "https://images.unsplash.com/photo-1512058564366-18510be2db19?w=800&auto=format&fit=crop",
  curry: "https://images.unsplash.com/photo-1603894584373-5ac82b2ae398?w=800&auto=format&fit=crop",
  salad: "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=800&auto=format&fit=crop",
  default: "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=800&auto=format&fit=crop",
};

function getDishImage(dish) {
  if (dish?.image_url && /^https?:\/\//i.test(dish.image_url)) {
    return dish.image_url;
  }

  const name = String(dish?.name || "").toLowerCase();

  if (/dosa|uttapam|idli|vada/.test(name)) return FOOD_IMAGES.dosa;
  if (/biryani|pulao/.test(name)) return FOOD_IMAGES.biryani;
  if (/pizza/.test(name)) return FOOD_IMAGES.pizza;
  if (/burger/.test(name)) return FOOD_IMAGES.burger;
  if (/noodle|chow mein|hakka/.test(name)) return FOOD_IMAGES.noodles;
  if (/paneer|kadai|shahi/.test(name)) return FOOD_IMAGES.paneer;
  if (/chicken|mutton|fish|tikka|kebab/.test(name)) return FOOD_IMAGES.chicken;
  if (/cake|ice cream|gulab jamun|brownie|dessert|sweet/.test(name)) return FOOD_IMAGES.dessert;
  if (/sandwich|wrap|roll/.test(name)) return FOOD_IMAGES.sandwich;
  if (/rice|fried rice|jeera/.test(name)) return FOOD_IMAGES.rice;
  if (/curry|dal|masala|gravy|chole|rajma/.test(name)) return FOOD_IMAGES.curry;
  if (/salad|fruit/.test(name)) return FOOD_IMAGES.salad;

  return FOOD_IMAGES.default;
}

function DishPhoto({ dish }) {
  const [image, setImage] = useState(() => getDishImage(dish));
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    setImage(getDishImage(dish));
    setFailed(false);
  }, [dish?.id, dish?.name, dish?.image_url]);

  return (
    <div className="dish-photo">
      <img
        src={image}
        alt={dish?.name || "Food"}
        loading="lazy"
        onError={() => {
          if (!failed) {
            setFailed(true);
            setImage(FOOD_IMAGES.default);
          }
        }}
      />

      {dish?.veg_type && (
        <span className={`food-type ${String(dish.veg_type).toLowerCase()}`}>
          {String(dish.veg_type).toLowerCase() === "veg"
            ? "VEG"
            : String(dish.veg_type).toLowerCase() === "nonveg"
              ? "NON-VEG"
              : "EGG"}
        </span>
      )}
    </div>
  );
}

/* ---------------- MARKDOWN CHAT RENDERER ---------------- */

function renderInlineMarkdown(text, keyPrefix = "inline") {
  const parts = String(text || "").split(
    /(\*\*.*?\*\*|\*.*?\*|`.*?`)/g
  );

  return parts.map((part, index) => {
    const key = `${keyPrefix}-${index}`;

    if (part.startsWith("**") && part.endsWith("**")) {
      return <strong key={key}>{part.slice(2, -2)}</strong>;
    }

    if (part.startsWith("*") && part.endsWith("*")) {
      return <em key={key}>{part.slice(1, -1)}</em>;
    }

    if (part.startsWith("`") && part.endsWith("`")) {
      return <code key={key}>{part.slice(1, -1)}</code>;
    }

    return part;
  });
}

function parseMarkdownTableRow(line) {
  return line
    .trim()
    .replace(/^\|/, "")
    .replace(/\|$/, "")
    .split("|")
    .map((cell) => cell.trim());
}

function isMarkdownTableSeparator(line) {
  return /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)+\|?\s*$/.test(
    line
  );
}

function MarkdownMessage({ content }) {
  const lines = String(content || "")
    .replace(/\r/g, "")
    .split("\n");

  const blocks = [];
  let paragraph = [];
  let listItems = [];
  let tableRows = [];

  const flushParagraph = () => {
    if (!paragraph.length) return;

    blocks.push(
      <p key={`paragraph-${blocks.length}`}>
        {renderInlineMarkdown(paragraph.join(" "), `p-${blocks.length}`)}
      </p>
    );

    paragraph = [];
  };

  const flushList = () => {
    if (!listItems.length) return;

    blocks.push(
      <ul key={`list-${blocks.length}`}>
        {listItems.map((item, index) => (
          <li key={index}>
            {renderInlineMarkdown(item, `li-${blocks.length}-${index}`)}
          </li>
        ))}
      </ul>
    );

    listItems = [];
  };

  const flushTable = () => {
    if (!tableRows.length) return;

    const validRows = tableRows.filter(
      (row) => !isMarkdownTableSeparator(row)
    );

    if (validRows.length > 0) {
      const parsedRows = validRows.map(parseMarkdownTableRow);
      const headers = parsedRows[0];

      blocks.push(
        <div className="chat-table-wrap" key={`table-${blocks.length}`}>
          <table className="chat-markdown-table">
            <thead>
              <tr>
                {headers.map((cell, index) => (
                  <th key={index}>
                    {renderInlineMarkdown(cell, `th-${index}`)}
                  </th>
                ))}
              </tr>
            </thead>

            <tbody>
              {parsedRows.slice(1).map((row, rowIndex) => (
                <tr key={rowIndex}>
                  {headers.map((_, cellIndex) => (
                    <td key={cellIndex}>
                      {renderInlineMarkdown(
                        row[cellIndex] || "—",
                        `td-${rowIndex}-${cellIndex}`
                      )}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
    }

    tableRows = [];
  };

  lines.forEach((rawLine) => {
    const line = rawLine.trim();

    if (!line) {
      flushParagraph();
      flushList();
      flushTable();
      return;
    }

    if (line.startsWith("|") && line.includes("|", 1)) {
      flushParagraph();
      flushList();
      tableRows.push(line);
      return;
    }

    flushTable();

    if (/^[-*]\s+/.test(line)) {
      flushParagraph();
      listItems.push(line.replace(/^[-*]\s+/, ""));
      return;
    }

    flushList();

    if (/^###\s+/.test(line)) {
      flushParagraph();

      blocks.push(
        <h4 key={`heading-${blocks.length}`}>
          {renderInlineMarkdown(line.replace(/^###\s+/, ""))}
        </h4>
      );

      return;
    }

    if (/^##\s+/.test(line) || /^#\s+/.test(line)) {
      flushParagraph();

      blocks.push(
        <h3 key={`heading-${blocks.length}`}>
          {renderInlineMarkdown(line.replace(/^#{1,2}\s+/, ""))}
        </h3>
      );

      return;
    }

    paragraph.push(line);
  });

  flushParagraph();
  flushList();
  flushTable();

  return <div className="markdown-message">{blocks}</div>;
}

/* ---------------- DISH FILTERS ---------------- */

function getRequestedDishFilter(message) {
  const value = String(message || "").toLowerCase();

  if (/\b(non[\s_-]*veg|non[\s_-]*vegetarian|noveg)\b/.test(value)) {
    return { veg_type: "nonveg" };
  }

  if (/\b(eggetarian|egg dishes|egg items|egg menu)\b/.test(value)) {
    return { veg_type: "egg" };
  }

  if (/\b(vegetarian|veg dishes|veg items|veg menu)\b/.test(value)) {
    return { veg_type: "veg" };
  }

  if (/\b(jain food|jain dishes|jain menu|jain options)\b/.test(value)) {
    return { jain_friendly: true };
  }

  return null;
}

function getVisibleDishes(dishes, filter) {
  if (!Array.isArray(dishes)) return [];
  if (!filter) return dishes;

  return dishes.filter((dish) => {
    if (
      filter.veg_type &&
      String(dish?.veg_type || "").toLowerCase() !== filter.veg_type
    ) {
      return false;
    }

    if (filter.jain_friendly && dish?.jain_friendly !== true) {
      return false;
    }

    return true;
  });
}

/* ---------------- MAIN APPLICATION ---------------- */

export default function Home() {
  const [s, setS] = useState(START);
  const [ready, setReady] = useState(false);

  const [form, setForm] = useState({
    diet: "veg",
    city: "Bengaluru",
    budget: 500,
    allergens: [],
  });

  const [authMode, setAuthMode] = useState("signup");
  const [credentials, setCredentials] = useState({
    email: "",
    password: "",
  });

  const [text, setText] = useState("");
  const [address, setAddress] = useState("");

  const [cart, setCart] = useState(null);
  const [preview, setPreview] = useState(null);
  const [second, setSecond] = useState(false);

  const [results, setResults] = useState([]);
  const [dishFilter, setDishFilter] = useState(null);

  const [tracked, setTracked] = useState(null);

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    try {
      const stored = JSON.parse(localStorage.getItem("genie") || "null");

      if (stored && typeof stored === "object") {
        setS({
          ...START,
          ...stored,
          messages: Array.isArray(stored.messages) ? stored.messages : [],
          orders: Array.isArray(stored.orders) ? stored.orders : [],
        });
      }
    } catch {
      localStorage.removeItem("genie");
    }

    setReady(true);
  }, []);

  useEffect(() => {
    if (ready) {
      localStorage.setItem("genie", JSON.stringify(s));
    }
  }, [s, ready]);

  useEffect(() => {
    if (!ready || !s.token) return;

    run(async () => {
      const data = await api("/api/cart");
      setCart(data.cart || null);
    });

    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [s.token, ready]);

  async function api(path, method = "GET", body, token = s.token) {
    const res = await fetch(`${API}${path}`, {
      method,
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
    });

    const data = await res.json().catch(() => ({}));

    if (res.status === 401) {
      setS(START);
      setCart(null);
      setResults([]);
      setDishFilter(null);
    }

    if (!res.ok) {
      const detail =
        typeof data.detail === "string"
          ? data.detail
          : `Request failed (${res.status})`;

      throw new Error(detail);
    }

    return data;
  }

  async function run(task) {
    setBusy(true);
    setError("");

    try {
      await task();
    } catch (e) {
      setError(e?.message || "Something went wrong. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  const showPreview = (value) => {
    setPreview(value || null);
    setSecond(false);
  };

  const remember = (id) => {
    if (!id) return;

    setS((current) => ({
      ...current,
      orders: [
        id,
        ...current.orders.filter((orderId) => orderId !== id),
      ],
    }));
  };

  const signUp = () =>
    run(async () => {
      const isSignup = authMode === "signup";
      const path = isSignup ? "/api/auth/signup" : "/api/auth/login";
      const payload = isSignup
        ? {
            ...credentials,
            ...form,
            budget: Number(form.budget),
          }
        : credentials;

      const data = await api(path, "POST", payload, "");

      if (!data.access_token) {
        throw new Error("Authentication failed. Please retry.");
      }

      if (data.profile) {
        setForm({
          diet: data.profile.diet || "veg",
          city: data.profile.city || "Bengaluru",
          budget: data.profile.budget || 500,
          allergens: data.profile.allergens || [],
        });
      }

      setS({
        ...START,
        token: data.access_token,
      });

      setResults([]);
      setDishFilter(null);
      setCart(null);
      setTracked(null);
      showPreview(null);
    });

  const send = () => {
    if (!text.trim() || busy) return;

    return run(async () => {
      const message = text.trim();

      const data = await api(
        "/api/genie/chat",
        "POST",
        {
          message,
          session_id: s.session,
        }
      );

      setText("");

      setS((current) => ({
        ...current,
        session: data.session_id,
        messages: [
          ...current.messages,
          {
            me: true,
            text: message,
          },
          {
            text: data.reply || "I could not generate a response.",
          },
        ],
      }));

      const currentResults = Array.isArray(data.tool_results)
        ? data.tool_results
        : [];

      setResults(currentResults);
      setDishFilter(getRequestedDishFilter(message));
      showPreview(data.preview);

      currentResults.forEach((result) => {
        const orderId = result?.order?.order?.order_id;
        if (orderId) remember(orderId);
      });

      const cartData = await api("/api/cart");
      setCart(cartData.cart || null);
    });
  };

  const changeCart = (path, method, body) =>
    run(async () => {
      const data = await api(path, method, body);
      setCart(data.cart || null);
      showPreview(null);
    });

  const makePreview = () =>
    run(async () => {
      const data = await api(
        "/api/orders/preview",
        "POST",
        {
          delivery_address: address.trim(),
        }
      );

      showPreview(data.preview);
    });

  const confirm = () => {
    if (!preview?.confirmation_id) return;

    const big = Number(preview.total_amount) > 2000;

    if (big && !second) {
      setSecond(true);
      return;
    }

    run(async () => {
      let highValueToken = null;

      if (big) {
        const confirmation = await api(
          "/api/orders/confirm-high-value",
          "POST",
          { confirmation_id: preview.confirmation_id }
        );
        highValueToken = confirmation.high_value_confirmation_token;
      }

      const data = await api(
        "/api/orders/place",
        "POST",
        {
          confirmation_id: preview.confirmation_id,
          high_value_confirmation_token: highValueToken,
        }
      );

      remember(data.order?.order_id);
      showPreview(null);
      setTracked(data.order || null);

      const cartData = await api("/api/cart");
      setCart(cartData.cart || null);
    });
  };

  const track = async (id) => {
    const data = await api(`/api/orders/${encodeURIComponent(id)}`);

    setTracked({
      order_id: id,
      ...(data.order || {}),
    });
  };

  const act = (path, method, body) =>
    run(async () => {
      await api(path, method, body);

      if (tracked?.order_id) {
        await track(tracked.order_id);
      }
    });

  const startNewProfile = () => {
    setS(START);

    setForm({
      diet: "veg",
      city: "Bengaluru",
      budget: 500,
      allergens: [],
    });

    setText("");
    setAddress("");
    setCart(null);
    showPreview(null);
    setResults([]);
    setDishFilter(null);
    setTracked(null);
    setError("");

    localStorage.removeItem("genie");
  };

  if (!ready) return null;

  /* ---------------- AUTHENTICATION SCREEN ---------------- */

  if (!s.token) {
    return (
      <main className="auth-page">
        <div className="auth-card">
          <div className="auth-brand">
            <div className="brand-icon">🧞</div>

            <div>
              <h1>Twiggy Genie</h1>
              <p>Your personal food ordering assistant</p>
            </div>
          </div>

          <div className="auth-banner">
            <div>
              <span className="eyebrow">FOOD, MADE PERSONAL</span>
              <h2>What are you craving today?</h2>
              <p>
                Discover restaurants and dishes that match your taste,
                diet and budget.
              </p>
            </div>
          </div>

          <div className="auth-fields">
            <label>
              <span>Email address</span>
              <input
                type="email"
                autoComplete="email"
                required
                value={credentials.email}
                onChange={(e) =>
                  setCredentials((current) => ({
                    ...current,
                    email: e.target.value,
                  }))
                }
                placeholder="you@example.com"
              />
            </label>

            <label>
              <span>Password</span>
              <input
                type="password"
                autoComplete={authMode === "signup" ? "new-password" : "current-password"}
                minLength={authMode === "signup" ? 8 : 1}
                required
                value={credentials.password}
                onChange={(e) =>
                  setCredentials((current) => ({
                    ...current,
                    password: e.target.value,
                  }))
                }
                placeholder={authMode === "signup" ? "At least 8 characters" : "Your password"}
              />
            </label>

            {authMode === "signup" && (
              <>
            <label>
              <span>Diet preference</span>

              <select
                value={form.diet}
                onChange={(e) =>
                  setForm({
                    ...form,
                    diet: e.target.value,
                  })
                }
              >
                {DIETS.map((diet) => (
                  <option key={diet} value={diet}>
                    {diet}
                  </option>
                ))}
              </select>
            </label>

            <label>
              <span>Your city</span>

              <select
                value={form.city}
                onChange={(e) =>
                  setForm({
                    ...form,
                    city: e.target.value,
                  })
                }
              >
                {CITIES.map((city) => (
                  <option key={city} value={city}>
                    {city}
                  </option>
                ))}
              </select>
            </label>

            <label>
              <span>Food budget (₹)</span>

              <input
                type="number"
                min="1"
                value={form.budget}
                onChange={(e) =>
                  setForm({
                    ...form,
                    budget: e.target.value,
                  })
                }
              />
            </label>

            <div className="allergen-section">
              <span className="field-label">
                Allergies and food restrictions
              </span>

              <div className="allergen-list">
                {ALLERGENS.map((allergen) => {
                  const selected = form.allergens.includes(allergen);

                  return (
                    <button
                      type="button"
                      key={allergen}
                      className={`allergen-chip ${selected ? "selected" : ""}`}
                      onClick={() =>
                        setForm((current) => ({
                          ...current,
                          allergens: selected
                            ? current.allergens.filter(
                                (item) => item !== allergen
                              )
                            : [...current.allergens, allergen],
                        }))
                      }
                    >
                      {selected ? "✓ " : "+ "}
                      {allergen.replace("_", " ")}
                    </button>
                  );
                })}
              </div>
            </div>
              </>
            )}

            {error && (
              <p role="alert" className="error-message">
                {error}
              </p>
            )}

            <button
              className="primary-button full-button"
              disabled={busy || Number(form.budget) <= 0}
              onClick={signUp}
            >
              {busy
                ? "Please wait..."
                : authMode === "signup"
                  ? "Create account"
                  : "Log in"}
              <span>→</span>
            </button>

            <button
              type="button"
              className="secondary-button full-button"
              disabled={busy}
              onClick={() => {
                setAuthMode((mode) => mode === "signup" ? "login" : "signup");
                setError("");
              }}
            >
              {authMode === "signup"
                ? "Already have an account? Log in"
                : "New to Twiggy Genie? Create an account"}
            </button>

            <p className="auth-footnote">
              Your food preferences help Genie find suitable options.
              Always check dish ingredients and allergen information
              before ordering.
            </p>
          </div>
        </div>
      </main>
    );
  }

  /* ---------------- MAIN APPLICATION ---------------- */

  return (
    <main className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-icon small">🧞</div>

          <div>
            <h1>Twiggy Genie</h1>
            <p>Your AI food companion</p>
          </div>
        </div>

        <div className="topbar-right">
          <div className="city-indicator">
            <span>📍</span>
            {form.city}
          </div>

          <button
            className="secondary-button"
            onClick={startNewProfile}
          >
            New profile
          </button>
        </div>
      </header>

      <div className="main-layout">
        <section className="main-column">
          <div className="welcome-banner">
            <div>
              <span className="eyebrow">
                YOUR PERSONAL FOOD ASSISTANT
              </span>

              <h2>Good food starts here.</h2>

              <p>
                Tell Genie what you feel like eating. It will help you
                discover food that matches your preferences.
              </p>
            </div>

            <div className="welcome-emoji">🍜</div>
          </div>

          {/* CHAT */}

          <section className="chat-section">
            <div className="section-heading">
              <div>
                <h2>Chat with Genie</h2>
                <p>Ask for restaurants, menus and dishes</p>
              </div>

              <span className="online-indicator">
                <span />
                Online
              </span>
            </div>

            <div className="chat-messages">
              {s.messages.length === 0 && (
                <div className="empty-chat">
                  <div className="empty-chat-icon">🍽️</div>
                  <h3>What would you like to eat?</h3>

                  <p>
                    Try asking for vegetarian restaurants, budget meals
                    or a specific dish.
                  </p>

                  <div className="suggestion-list">
                    {[
                      "Find vegetarian restaurants",
                      "Show me food under ₹300",
                      "Show me paneer dishes",
                    ].map((suggestion) => (
                      <button
                        key={suggestion}
                        onClick={() => setText(suggestion)}
                      >
                        {suggestion}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {s.messages.map((message, index) => (
                <div
                  key={`${index}-${message.me ? "user" : "genie"}`}
                  className={`message-row ${
                    message.me ? "user-message" : "genie-message"
                  }`}
                >
                  {!message.me && (
                    <div className="message-avatar">🧞</div>
                  )}

                  <div className="message-bubble">
                    {message.me ? (
                      message.text
                    ) : (
                      <MarkdownMessage content={message.text} />
                    )}
                  </div>
                </div>
              ))}
            </div>

            <div className="chat-input-area">
              <input
                value={text}
                placeholder="Ask Genie... e.g. spicy food under ₹300"
                onChange={(e) => setText(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !busy) {
                    send();
                  }
                }}
              />

              <button
                className="primary-button send-button"
                disabled={busy || !text.trim()}
                onClick={send}
              >
                {busy ? "..." : "Send"}
                <span>➤</span>
              </button>
            </div>

            {error && (
              <p role="alert" className="error-message">
                {error}
              </p>
            )}
          </section>

          {/* RESTAURANT AND DISH RESULTS */}

          {results.map((result, resultIndex) => {
            const restaurants = Array.isArray(result?.restaurants)
              ? result.restaurants
              : [];

            const dishes = getVisibleDishes(
              result?.dishes,
              dishFilter
            );

            return (
              <section
                key={`result-${resultIndex}`}
                className="results-section"
              >
                {restaurants.length > 0 && (
                  <>
                    <div className="section-heading">
                      <div>
                        <h2>Restaurants for you</h2>
                        <p>Choose a restaurant to explore its menu</p>
                      </div>
                    </div>

                    <div className="restaurant-grid">
                      {restaurants.slice(0, 6).map((restaurant) => (
                        <button
                          type="button"
                          key={restaurant.id}
                          className="restaurant-card"
                          onClick={() =>
                            setText(
                              `Show the menu of ${restaurant.name} (${restaurant.id})`
                            )
                          }
                        >
                          <div className="restaurant-image">
                            <img
                              src={
                                restaurant.image_url ||
                                FOOD_IMAGES.default
                              }
                              alt={restaurant.name}
                              loading="lazy"
                              onError={(e) => {
                                e.currentTarget.src =
                                  FOOD_IMAGES.default;
                              }}
                            />

                            {restaurant.is_open === false && (
                              <span className="closed-label">
                                Closed
                              </span>
                            )}
                          </div>

                          <div className="restaurant-info">
                            <h3>{restaurant.name}</h3>

                            <p>
                              {restaurant.cuisine || "Restaurant"}
                            </p>

                            <div className="restaurant-meta">
                              {restaurant.rating != null && (
                                <span>★ {restaurant.rating}</span>
                              )}

                              {restaurant.estimated_delivery_minutes !=
                                null && (
                                <span>
                                  {restaurant.estimated_delivery_minutes} min
                                </span>
                              )}
                            </div>
                          </div>
                        </button>
                      ))}
                    </div>
                  </>
                )}

                {dishes.length > 0 && (
                  <>
                    <div className="section-heading dish-heading">
                      <div>
                        <h2>Explore dishes</h2>
                        <p>Food options matching your request</p>
                      </div>

                      <span className="result-count">
                        {dishes.length} dishes
                      </span>
                    </div>

                    <div className="dish-grid">
                      {dishes.map((dish, dishIndex) => (
                        <article
                          key={
                            dish.id || `${resultIndex}-${dishIndex}`
                          }
                          className="dish-card"
                        >
                          <DishPhoto dish={dish} />

                          <div className="dish-content">
                            <div className="dish-title-row">
                              <h3>{dish.name}</h3>

                              {dish.rating != null && (
                                <span className="dish-rating">
                                  ★ {dish.rating}
                                </span>
                              )}
                            </div>

                            <p className="dish-description">
                              {dish.description || "Freshly prepared"}
                            </p>

                            <div className="dish-price-row">
                              <strong>₹{dish.price}</strong>

                              <button
                                className="add-food-button"
                                disabled={busy || !dish.id}
                                onClick={() =>
                                  changeCart(
                                    "/api/cart/items",
                                    "POST",
                                    {
                                      dish_id: dish.id,
                                      quantity: 1,
                                    }
                                  )
                                }
                              >
                                + Add
                              </button>
                            </div>

                            <div className="dish-details">
                              <span>
                                {dish.veg_type || "Unspecified"}
                              </span>

                              {dish.jain_friendly === true && (
                                <span>Jain friendly</span>
                              )}
                            </div>

                            <p className="dish-allergens">
                              Allergens:{" "}
                              {Array.isArray(dish.allergens) &&
                              dish.allergens.length
                                ? dish.allergens.join(", ")
                                : "Not specified"}
                            </p>
                          </div>
                        </article>
                      ))}
                    </div>
                  </>
                )}
              </section>
            );
          })}

          {results.length > 0 &&
            dishFilter &&
            results.every(
              (result) =>
                !getVisibleDishes(result?.dishes, dishFilter).length
            ) &&
            results.some(
              (result) =>
                Array.isArray(result?.dishes) &&
                result.dishes.length > 0
            ) && (
              <p className="info-message">
                No dishes matching this requested category were
                returned. Your saved diet and allergy restrictions
                still apply.
              </p>
            )}
        </section>

        {/* SIDEBAR */}

        <aside className="sidebar">
          <section className="sidebar-card cart-card">
            <div className="sidebar-title">
              <div>
                <h2>Your cart</h2>
                <p>{cart?.items?.length || 0} items</p>
              </div>

              <div className="cart-icon">🛒</div>
            </div>

            <div className="cart-items">
              {cart?.items?.length > 0 ? (
                cart.items.map((item) => (
                  <div key={item.dish_id} className="cart-item">
                    <div className="cart-item-info">
                      <strong>{item.name}</strong>

                      <span>
                        ₹{item.price} × {item.quantity}
                      </span>
                    </div>

                    <div className="quantity-controls">
                      <button
                        aria-label={`Decrease ${item.name} quantity`}
                        disabled={busy}
                        onClick={() =>
                          item.quantity > 1
                            ? changeCart(
                                `/api/cart/items/${item.dish_id}`,
                                "PUT",
                                {
                                  quantity: item.quantity - 1,
                                }
                              )
                            : changeCart(
                                `/api/cart/items/${item.dish_id}`,
                                "DELETE"
                              )
                        }
                      >
                        −
                      </button>

                      <span>{item.quantity}</span>

                      <button
                        aria-label={`Increase ${item.name} quantity`}
                        disabled={busy || item.quantity >= 20}
                        onClick={() =>
                          changeCart(
                            `/api/cart/items/${item.dish_id}`,
                            "PUT",
                            {
                              quantity: item.quantity + 1,
                            }
                          )
                        }
                      >
                        +
                      </button>
                    </div>
                  </div>
                ))
              ) : (
                <div className="empty-cart">
                  <div>🛍️</div>
                  <p>Your cart is empty</p>
                  <span>Add dishes to start your order.</span>
                </div>
              )}
            </div>

            <div className="cart-total">
              <span>Subtotal</span>
              <strong>₹{cart?.total_amount || 0}</strong>
            </div>

            {cart?.items?.length > 0 && (
              <div className="checkout-fields">
                <label>
                  Delivery address

                  <input
                    placeholder="Enter your complete address"
                    value={address}
                    onChange={(e) => {
                      setAddress(e.target.value);
                      showPreview(null);
                    }}
                  />
                </label>

                <button
                  className="primary-button full-button"
                  disabled={busy || address.trim().length < 5}
                  onClick={makePreview}
                >
                  Preview order
                  <span>→</span>
                </button>
              </div>
            )}
          </section>

          {/* ORDER PREVIEW */}

          {preview && (
            <section className="sidebar-card preview-card">
              <div className="sidebar-title">
                <div>
                  <h2>Order preview</h2>
                  <p>Review before confirming</p>
                </div>

                <span>🧾</span>
              </div>

              <h3 className="preview-restaurant">
                {preview.restaurant_name}
              </h3>

              {preview.items?.map((item) => (
                <div
                  className="preview-item"
                  key={item.dish_id}
                >
                  <span>
                    {item.name} × {item.quantity}
                  </span>

                  <strong>₹{item.subtotal}</strong>
                </div>
              ))}

              <div className="preview-total">
                <span>Total amount</span>
                <strong>₹{preview.total_amount}</strong>
              </div>

              <p className="preview-address">
                Deliver to: {preview.delivery_address}
              </p>

              {preview.estimated_delivery_minutes != null && (
                <p className="delivery-estimate">
                  Estimated delivery:{" "}
                  {preview.estimated_delivery_minutes} min
                </p>
              )}

              {second && (
                <p className="warning-message">
                  This order is above ₹2,000. Please confirm once more.
                </p>
              )}

              <button
                className="primary-button full-button"
                disabled={busy}
                onClick={confirm}
              >
                {second ? "Yes, confirm again" : "Confirm order"}
              </button>

              <button
                className="text-button full-button"
                onClick={() => showPreview(null)}
              >
                Cancel preview
              </button>
            </section>
          )}

          {/* ORDERS AND TRACKING */}

          {s.orders.length > 0 && (
            <section className="sidebar-card orders-card">
              <div className="sidebar-title">
                <div>
                  <h2>Your orders</h2>
                  <p>Track your recent orders</p>
                </div>

                <span>📦</span>
              </div>

              <div className="order-list">
                {s.orders.map((id) => (
                  <button
                    key={id}
                    className="order-track-button"
                    onClick={() => run(() => track(id))}
                  >
                    <span>Order #{id.slice(0, 8)}</span>
                    <span>Track →</span>
                  </button>
                ))}
              </div>

              {tracked && (
                <div className="tracked-order">
                  <div className="tracked-order-header">
                    <h3>Order details</h3>

                    <span className="status-pill">
                      {tracked.status}
                    </span>
                  </div>

                  <p>{tracked.restaurant_name}</p>
                  <strong>₹{tracked.total_amount}</strong>

                  <p className="order-id-text">
                    {tracked.order_id}
                  </p>

                  {NEXT[tracked.status] && (
                    <button
                      className="secondary-button full-button"
                      disabled={busy}
                      onClick={() =>
                        act(
                          `/api/orders/${tracked.order_id}/status?new_status=${NEXT[tracked.status]}`,
                          "PATCH"
                        )
                      }
                    >
                      Demo: next status
                    </button>
                  )}

                  {["PLACED", "ACCEPTED"].includes(tracked.status) && (
                    <button
                      className="danger-button full-button"
                      disabled={busy}
                      onClick={() =>
                        act(
                          `/api/orders/${tracked.order_id}/cancel`,
                          "POST",
                          {}
                        )
                      }
                    >
                      Cancel order
                    </button>
                  )}
                </div>
              )}
            </section>
          )}

          <div className="safety-note">
            <span>🛡️</span>

            <p>
              Genie uses your saved food preferences and allergy
              information when finding dishes. Always verify
              ingredients with the restaurant.
            </p>
          </div>
        </aside>
      </div>

      <footer className="app-footer">
        <span>🧞 Twiggy Genie</span>
        <span>Food discovery made easier.</span>
      </footer>
    </main>
  );
}
