import tkinter as tk

questions = [
    ("单选    12 + 8 等于多少？", ["计算结果为 16","计算结果为 18","计算结果为 20","计算结果为 22"]),
    ("多选    以下哪些数是偶数？", ["整数 2","整数 3","整数 4","整数 5"]),
    ("单选    一小时有多少分钟？", ["共有 30 分钟","共有 60 分钟","共有 90 分钟","共有 120 分钟"])
]
root = tk.Tk()
root.title("知练 · 本地练习题")
root.geometry("550x470")
root.resizable(False,False)
root.configure(bg="white")
i = 0
title = tk.Label(root, bg="white",font=("Microsoft YaHei UI",16),anchor="w")
title.place(x=30,y=25,width=490,height=50)
values = [tk.IntVar() for _ in range(4)]
buttons = []
for j in range(4):
    btn = tk.Checkbutton(root, variable=values[j], bg="white", activebackground="white", anchor="w", font=("Microsoft YaHei UI",16))
    btn.place(x=32,y=90+j*68,width=465,height=58)
    buttons.append(btn)


def render():
    question, options = questions[i]
    title.config(text=f"{i+1}/3   {question}")
    for j,btn in enumerate(buttons):
        values[j].set(0)
        btn.config(text=f"       {'ABCD'[j]}.   {options[j]}")


def advance():
    global i
    if i<2:
        i+=1
        render()


tk.Button(root,text="下一题",font=("Microsoft YaHei UI",13),command=advance).place(x=345,y=385,width=155,height=52)
render()
if __name__ == "__main__":
    root.mainloop()


