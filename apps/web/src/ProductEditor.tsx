import { useState } from "react";
import type { FormEvent } from "react";
import { api, message, money, priceToMinor, stockValue } from "./api";
import type { Product, Variant } from "./api";

interface Props {
  product: Product;
  token: string;
  onChange: () => void;
}

function VariantEditor({
  variant, token, onChange,
}: { variant: Variant; token: string; onChange: () => void }) {
  const [price, setPrice] = useState((variant.unit_price_minor / 100).toFixed(2));
  const [stock, setStock] = useState(String(variant.stock));
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [saving, setSaving] = useState(false);

  async function save(event: FormEvent) {
    event.preventDefault();
    setError("");
    setNotice("");
    setSaving(true);
    try {
      await api<Variant>(`/api/catalog/variants/${variant.id}`, token, {
        method: "PATCH",
        body: JSON.stringify({ unit_price_minor: priceToMinor(price), stock: stockValue(stock) }),
      });
      setNotice("Saved");
      onChange();
    } catch (error) {
      setError(message(error));
    } finally {
      setSaving(false);
    }
  }

  return (
    <form className="variant-row" onSubmit={save}>
      <div><strong>{variant.color} / {variant.size}</strong><small>{variant.sku}</small></div>
      <label>Price (PKR)<input aria-label={`Price for ${variant.sku}`} inputMode="decimal"
        value={price} onChange={(event) => setPrice(event.target.value)} required /></label>
      <label>Stock<input aria-label={`Stock for ${variant.sku}`} inputMode="numeric"
        value={stock} onChange={(event) => setStock(event.target.value)} required /></label>
      <button className="secondary" disabled={saving}>{saving ? "Saving..." : "Save variant"}</button>
      {error && <p className="error row-message" role="alert">{error}</p>}
      {notice && <p className="row-message" role="status">{notice}</p>}
    </form>
  );
}

export default function ProductEditor({ product, token, onChange }: Props) {
  const [title, setTitle] = useState(product.title);
  const [description, setDescription] = useState(product.description);
  const [category, setCategory] = useState(product.category);
  const [active, setActive] = useState(product.active);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [saving, setSaving] = useState(false);

  async function save(event: FormEvent) {
    event.preventDefault();
    setSaving(true);
    setError("");
    setNotice("");
    try {
      await api<Product>(`/api/catalog/products/${product.id}`, token, {
        method: "PATCH", body: JSON.stringify({ title, description, category, active }),
      });
      setNotice("Product saved");
      onChange();
    } catch (error) {
      setError(message(error));
    } finally {
      setSaving(false);
    }
  }

  return (
    <section className="panel editor" aria-label="Product editor">
      <div className="section-heading"><h2>Edit product</h2><span className="tag">Live API</span></div>
      <form className="stack" onSubmit={save}>
        <label>Product title<input value={title} maxLength={160} required
          onChange={(event) => setTitle(event.target.value)} /></label>
        <label>Description<textarea value={description} maxLength={5000} required
          onChange={(event) => setDescription(event.target.value)} /></label>
        <label>Category<input value={category} maxLength={60} required
          onChange={(event) => setCategory(event.target.value)} /></label>
        <label className="checkbox"><input type="checkbox" checked={active}
          onChange={(event) => setActive(event.target.checked)} />Active in customer catalog</label>
        <button disabled={saving}>{saving ? "Saving..." : "Save product"}</button>
        {error && <p className="error" role="alert">{error}</p>}
        {notice && <p role="status">{notice}</p>}
      </form>
      <h3>Variants <small>{product.variants.length} options</small></h3>
      <p className="muted">Prices and stock are live database values, never embedded knowledge.</p>
      {product.variants.map((variant) =>
        <VariantEditor key={variant.id} variant={variant} token={token} onChange={onChange} />)}
    </section>
  );
}

export function NewProduct({ token, onCreated }: {
  token: string; onCreated: (id: string) => void;
}) {
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const field = (name: string) => String(data.get(name) ?? "");
    setError("");
    setSaving(true);
    try {
      const result = await api<Product>("/api/catalog/products", token, {
        method: "POST",
        body: JSON.stringify({
          title: field("title"), description: field("description"), category: field("category"),
          variants: [{
            sku: field("sku"), size: field("size"), color: field("color"),
            unit_price_minor: priceToMinor(field("price")), stock: stockValue(field("stock")),
          }],
        }),
      });
      onCreated(result.id);
    } catch (error) {
      setError(message(error));
    } finally {
      setSaving(false);
    }
  }
  return (
    <section className="panel editor">
      <h2>Add a product</h2>
      <p className="muted">Start with one variant. Additional-variant administration is planned.</p>
      <form onSubmit={create} className="stack">
        <label>Product title<input name="title" maxLength={160} required /></label>
        <label>Description<textarea name="description" maxLength={5000} required /></label>
        <label>Category<input name="category" maxLength={60} required /></label>
        <label>SKU<input name="sku" pattern="[A-Z0-9][A-Z0-9_-]{0,63}" maxLength={64} required /></label>
        <label>Size<input name="size" maxLength={20} required /></label>
        <label>Color<input name="color" maxLength={40} required /></label>
        <label>Price (PKR)<input name="price" inputMode="decimal" required /></label>
        <label>Stock<input name="stock" inputMode="numeric" required /></label>
        <button disabled={saving}>{saving ? "Creating..." : "Create product"}</button>
        {error && <p className="error" role="alert">{error}</p>}
      </form>
    </section>
  );
}

export function ProductSummary({ product, selected, onSelect }: {
  product: Product; selected: boolean; onSelect: () => void;
}) {
  const totalStock = product.variants.reduce((total, variant) => total + variant.stock, 0);
  const minimum = Math.min(...product.variants.map((variant) => variant.unit_price_minor));
  return (
    <button className={`product-card ${selected ? "selected" : ""}`} onClick={onSelect}
      aria-pressed={selected}>
      <span className="product-initial" aria-hidden="true">{product.title.charAt(0)}</span>
      <span className="product-copy"><strong>{product.title}</strong>
        <small>{product.category} / {product.variants.length} variants</small>
        <span>{money(minimum)} <span className="muted">onwards</span></span></span>
      <span className={`tag ${!product.active || totalStock === 0 ? "warning" : ""}`}>
        {!product.active ? "Archived" : totalStock === 0 ? "Out of stock" : `${totalStock} in stock`}
      </span>
    </button>
  );
}
