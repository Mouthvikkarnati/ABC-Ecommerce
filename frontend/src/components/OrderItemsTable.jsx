import { formatMoney } from "../utils/formatters";

export default function OrderItemsTable({ items, className = "shopping-table" }) {
  return (
    <div className="shopping-table-wrap">
      <table className={className}>
        <thead>
          <tr><th>Product</th><th>Quantity</th><th>Price</th><th>Subtotal</th></tr>
        </thead>
        <tbody>
          {items?.map((item, index) => (
            <tr key={item.order_detail_id ?? index}>
              <td>{item.product_name}</td>
              <td>{item.quantity}</td>
              <td>{formatMoney(item.price)}</td>
              <td>{formatMoney(item.sub_total)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
