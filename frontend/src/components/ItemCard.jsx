import { Link } from "react-router-dom";
import { formatDate } from "../utils";
import Icon from "./Icon";
import { StatusBadge, TypeBadge, itemName } from "./ui";

// One lost or found report, shown as a card. `children` are extra buttons under the text.
export default function ItemCard({ item, showStatus = false, children }) {
  const photo = item.photos?.[0];
  return (
    <article className="card item-card">
      <Link to={`/items/${item.id}`} className="item-media" tabIndex={-1} aria-hidden="true">
        {photo ? (
          <img src={photo.image} alt="" loading="lazy" />
        ) : (
          <span className="placeholder">
            <Icon name="image" size={32} />
            <span>No photo</span>
          </span>
        )}
        <TypeBadge type={item.item_type} />
      </Link>
      <div className="item-body">
        <span className="item-cat"><Icon name="tag" size={13} /> {item.title ? item.category_name : "Category"}</span>
        <h3 className="item-title">
          <Link to={`/items/${item.id}`}>{itemName(item)}</Link>
        </h3>
        <p className="item-desc">{item.description}</p>
        <p className="meta">
          <span>
            <Icon name="pin" size={15} /> {item.location_name}
          </span>
          <span>
            <Icon name="calendar" size={15} /> {formatDate(item.date)}
          </span>
        </p>
        <div className="item-footer">
          {showStatus ? <StatusBadge status={item.status} /> : <span />}
          <Link className="btn btn-light btn-sm" to={`/items/${item.id}`}>
            View Details <Icon name="arrow-right" size={14} />
          </Link>
          {children && <div className="item-actions">{children}</div>}
        </div>
      </div>
    </article>
  );
}
