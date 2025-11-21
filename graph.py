# === graph.py ===
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg


def plot_graph(frame, nodes):
    # مسح العناصر السابقة في الإطار
    for widget in frame.winfo_children():
        widget.destroy()

    # إنشاء شكل ومحور جديدين
    fig, ax = plt.subplots(figsize=(8, 6))

    depot = [n for n in nodes if n.id == 0][0]
    customers = [n for n in nodes if n.id != 0]

    # رسم المستودع
    ax.scatter(depot.x, depot.y, c='red', s=100, marker='o', label='Depot', zorder=3)

    # رسم العملاء
    for idx, cust in enumerate(customers):
        ax.scatter(
            cust.x, cust.y, facecolors='none', edgecolors='blue', linewidths=1.5,
            s=80, marker='s', zorder=2, label='Customer' if idx == 0 else None
        )

    ax.set_title("Customer Map")
    ax.axis("equal")
    ax.grid(True)
    ax.legend()
    fig.tight_layout()

    # تضمين الرسم في Tkinter
    canvas = FigureCanvasTkAgg(fig, master=frame)
    canvas.draw()
    canvas.get_tk_widget().pack(fill='both', expand=True)

    return fig, ax  # إرجاع مراجع الشكل والمحور


def plot_routes(ax, routes, nodes):
    id_to_node = {node.id: node for node in nodes}
    colors = plt.cm.get_cmap('tab10', len(routes))

    # رسم جميع المسارات
    for idx, route in enumerate(routes):
        coords = [(id_to_node[n].x, id_to_node[n].y) for n in route]
        xs, ys = zip(*coords)
        ax.plot(
            xs, ys,
            color=colors(idx),
            linewidth=1.8,
            label=f'Route {idx + 1}',
            zorder=1
        )

    # إضافة العناصر المرئية
    ax.legend(loc='upper right', fontsize=8)
    plt.draw()