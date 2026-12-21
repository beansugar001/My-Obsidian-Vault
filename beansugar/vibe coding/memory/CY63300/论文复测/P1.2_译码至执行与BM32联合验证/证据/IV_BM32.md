# Table IV BM32 

单位为周期。每格依次为论文 / 本次（偏差）。红色表示绝对偏差超过 5%。IV 为事件窗口对照，异常截至检出。bounds_read 代表四类读写子项，明细见 IV.csv。

|场景|BASE|SEHTAG|Extra|Sec.stalls|
|---|---|---|---|---|
|free-pool|<span style="color:#b3261e">7 / 9.00（+28.57%）</span>|<span style="color:#b3261e">11.2 / 9.00（-19.64%）</span>|<span style="color:#b3261e">4.2 / 0.00（-100.00%）</span>|<span style="color:#b3261e">3 / 5.00（+66.67%）</span>|
|reuse|<span style="color:#b3261e">6.5 / 9.00（+38.46%）</span>|9.3 / 9.00（-3.23%）|<span style="color:#b3261e">2.8 / 0.00（-100.00%）</span>|<span style="color:#b3261e">2 / 5.00（+150.00%）</span>|
|near-full|<span style="color:#b3261e">7.1 / 9.00（+26.76%）</span>|<span style="color:#b3261e">18.5 / 9.00（-51.35%）</span>|<span style="color:#b3261e">11.4 / 0.00（-100.00%）</span>|<span style="color:#b3261e">10.2 / 5.00（-50.98%）</span>|
|normal|<span style="color:#b3261e">5.4 / 6.00（+11.11%）</span>|<span style="color:#b3261e">9.8 / 8.00（-18.37%）</span>|<span style="color:#b3261e">4.4 / 2.00（-54.55%）</span>|<span style="color:#b3261e">3.2 / 4.00（+25.00%）</span>|
|df|—|<span style="color:#b3261e">7.5 / 7.00（-6.67%）</span>|—|<span style="color:#b3261e">2.5 / 5.00（+100.00%）</span>|
|LDhit|—|2 / 2.00（+0.00%）|—|<span style="color:#b3261e">0.1 / 0.00（-100.00%）</span>|
|LDmiss|—|5.2 / 5.00（-3.85%）|—|<span style="color:#b3261e">3.2 / 3.00（-6.25%）</span>|
|CheckedHit|2 / 2.00（+0.00%）|2.1 / 2.00（-4.76%）|<span style="color:#b3261e">0.1 / 0.00（-100.00%）</span>|<span style="color:#b3261e">0.1 / 0.00（-100.00%）</span>|
|CheckedMiss|2 / 2.00（+0.00%）|5.1 / 5.00（-1.96%）|3.1 / 3.00（-3.23%）|3 / 3.00（+0.00%）|
|Bounds/UAF|—|<span style="color:#b3261e">9.6 / 2.00（-79.17%）</span>|—|<span style="color:#b3261e">3.7 / 0.00（-100.00%）</span>|
