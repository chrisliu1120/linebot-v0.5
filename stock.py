import time
import requests
import json
from copy import deepcopy     #深層拷貝

with open('flexmessage/body_body.json', encoding='utf-8') as f:   #把flex_body檔讀進來
    body_body = json.load(f)

# 查詢股價進入點
def stockprice(stock_codes_list, TSEno):
    '''
    查詢股價的函式。

    傳入參數
        串列(list)：股票代碼;EX['2330', '2891'];最少1個元素
        TSEno(字典)：上市股票代碼
    回傳：
        st_list: flex的body部分的字典
        retext: 單純文字訊息
    '''
    st_list = []                           #用來裝flexmessage
    retext = []                            #用來裝text，最後再用.join組合起來

    for stock_codes in stock_codes_list:
        if stock_codes in TSEno:
            codeno = f'tse_{stock_codes}.tw'
        else:
            codeno = f'otc_{stock_codes}.tw'
        #timestamp = int(time.time() * 1000)
        api_url = f"https://mis.twse.com.tw/stock/api/getStockInfo.jsp?json=1&ex_ch={codeno}"
        rate = requests.get(api_url)
        req = rate.json()
        stock_data = req['msgArray']

        # --- 取值邏輯 ---
        code = stock_data[0].get('c')
        name = stock_data[0].get('n')
        price = stock_data[0].get('z', '-')
        bid_price = stock_data[0].get('b', '_').split('_')[0]
        yesterday_price = stock_data[0].get('y', '-')
        source = "(成交)"
        vol = stock_data[0].get('v', 'N/A')
        # --- 價格取值邏輯 ---
        if price == '-':
            if bid_price and bid_price != '-':
                price = bid_price
                source = "(委買)"
            elif yesterday_price and yesterday_price != '-':
                price = yesterday_price
                source = "(昨收)"
        price_int = price[0:-2]                 #prince值為字串，所以取到倒數兩位數
        # --- 漲跌計算邏輯 ---
        change = "N/A"
        percentage = "N/A"
        updown = "N/A"
        if yesterday_price != '-' and price != '-':
            change_val = float(price) - float(yesterday_price)
            global color
            if change_val > 0:
                updown = "▲"
                color = "#FF0000"
            elif change_val < 0:
                updown = "▼"
                color = "#009100"
            elif change_val == 0:
                updown = "--"
                color = "#000000"

            percentage_val = (change_val / float(yesterday_price)) * 100

            change = f"{updown}{abs(change_val):.2f}"
            percentage = f"{abs(percentage_val):.2f}%"
        quotes = {}
        quotes = {
            '股票代碼': code,
            '公司簡稱': stock_data[0].get('n', 'N/A'),
            '成交價': price_int,
            '來源': source,
	    '漲跌':updown,
            '成交量': vol,
                }
        new = deepcopy(body_body)
        new['contents'][0]['contents'][0]['text'] = stock_data[0].get('n', 'N/A')
        new['contents'][1]['contents'][0]['text'] = price_int
        new['contents'][1]['contents'][0]['color'] = color
        new['contents'][2]['contents'][0]['text'] = f'{change}'
        new['contents'][2]['contents'][0]['color'] = color
        new['contents'][2]['contents'][1]['text'] = f'{percentage}'
        new['contents'][2]['contents'][1]['color'] = color
        #將flex改完裝進st_list裡面
        st_list.append(new)

        text = f"---------\n{name}\n最新成交價:{price_int}{source}\n漲跌:{change}＊漲跌幅:{percentage}\n成交量:{vol}"
        retext.append(text)
    break_text = '\n'.join(retext)
    return break_text, st_list


if __name__ == '__main__':
    list = ['2330']
    #b_text = stockprice(list)
    #print(b_text)
    b_text, st_list = stockprice(list)
    print(b_text, st_list)
