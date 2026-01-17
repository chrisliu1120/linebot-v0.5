from google.cloud import firestore
from flask import Flask, request, abort
from copy import deepcopy     #深層拷貝

from linebot.v3 import (
    WebhookHandler
)
from linebot.v3.exceptions import (
    InvalidSignatureError
)
from linebot.v3.messaging import (
    Configuration,
    ApiClient,
    MessagingApi,
    ReplyMessageRequest,
    FlexMessage,                 #泡泡訊息flex要引入
    FlexContainer,               #泡泡訊息flex要引入
    QuickReply,                  #快速覆回覆要加入
    QuickReplyItem,              #快速覆回覆要加入
    MessageAction,               #快速覆回覆要加入
    TextMessage
)
from linebot.v3.webhooks import (
    MessageEvent,
    FollowEvent,
    UnfollowEvent,
    TextMessageContent
)


from stock import stockprice
from focus import checktime, replyitem
import time
import requests
import json
import os



with open('env.json', encoding='utf-8') as f: #把env檔讀進來
    env = json.load(f)

with open('TSEno.json', encoding='utf-8') as f: #把上市代碼檔讀進來
    global TSEno
    TSEno = json.load(f)

with open('OTCno.json', encoding='utf-8') as f: #把上櫃代碼檔讀進來
    global OTCno
    OTCno = json.load(f)

with open('flexmessage/bubble.json', encoding='utf-8') as f: #把env檔讀進來
    bubble = json.load(f)
with open('flexmessage/hero.json', encoding='utf-8') as f: #把env檔讀進來
    hero = json.load(f)
with open('flexmessage/body.json', encoding='utf-8') as f: #把env檔讀進來
    body = json.load(f)
with open('flexmessage/body_title.json', encoding='utf-8') as f: #把env檔讀進來
    body_title = json.load(f)
with open('flexmessage/body_body.json', encoding='utf-8') as f: #把env檔讀進來
    body_body = json.load(f)


# 初始化 Firestore 資料庫客戶端
firestore_client = firestore.Client.from_service_account_json('stockapi.json')
# 指定 Firestore 中的 'stockDB' 集合 (Collection)
collection = firestore_client.collection('stockDB')


#合併股票代碼
all_stock = {**TSEno, **OTCno}



#LINEBOT SDK
app = Flask(__name__)


configuration = Configuration(access_token = env.get('ACCESS_TOKEN'))
handler = WebhookHandler(env.get('CHANNEL_SECRET'))


@app.route("/callback", methods=['POST'])
def callback():
    # get X-Line-Signature header value
    signature = request.headers['X-Line-Signature']

    # get request body as text
    body = request.get_data(as_text=True)
    app.logger.info("Request body: " + body)

    # handle webhook body
    try:
        handler.handle(body, signature)
    except InvalidSignatureError:
        app.logger.info("Invalid signature. Please check your channel access token/channel secret.")
        abort(400)

    return 'OK'


@handler.add(MessageEvent, message=TextMessageContent)
def handle_message(event):
    #--- 3. 在這裡組裝 Flex Message (確保每次都是新的) ---
    # 使用 deepcopy 確保不汙染原始模板
    current_bubble = deepcopy(bubble)
    current_hero = deepcopy(hero)
    current_body = deepcopy(body)
    current_body_title = deepcopy(body_title)
    current_body_body = deepcopy(body_body)

    # 組合模板結構
    # 這裡假設你的 body.json 結構裡有 contents 陣列
    current_body['body']['contents'].append(current_body_title)

    current_bubble['hero'] = current_hero['hero']
    current_bubble['body'] = current_body['body']

    #-----------------------------------------------------
    print(event.message.text)
    print(event.source.user_id)
    messages = []

    # 提取 user_id
    user_id = event.source.user_id
    # 提取 text(使用者輸入的股票代號)
    message_text = event.message.text
    q = ['Q', 'q']
    if message_text in q:
        text = '下面是你常查詢的四檔股票'
        reply = replyitem(user_id)
        items = []                        #創建一個空list用來包泡泡訊息

        for item in reply:
            item = QuickReplyItem(action=MessageAction(label = item,text = item))
            items.append(item)

        quick_reply = QuickReply(items=items)
        messages.append(TextMessage(text=text, quick_reply=quick_reply))



    # 執行查詢股價主要程式區塊，分爲flex版本與文字版本
    else:
        user_input = message_text.strip()       # 去除前後空白
        stock_codes_list = user_input.split()   # 依空格切割出list

        #先確認list[0]是不是圖形版關鍵字
        pic = ['Pic', 'pic']
        if stock_codes_list[0] in pic:
            stock_codes_list.pop(0)
            retext, new_body_dict = stockprice(stock_codes_list, TSEno)   #用查股價函式產生新的body字典
            current_bubble['body']['contents'].extend(new_body_dict)
            flex_message = FlexMessage(altText = 'test', contents = FlexContainer.from_dict(current_bubble)) #用讀json字典的方式>對應讀json
            messages.append(flex_message)



        #沒有關鍵字執行文字版查詢
        else:
            retext, new_body_dict = stockprice(stock_codes_list, TSEno)      #執行股價查詢回傳兩個變數取text的變數
            messages.append(TextMessage(text=retext))
        #if stock_codes in all_stock:

         #   checktime(stock_codes, user_id)   #執行紀錄股票查詢計次的函式


    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        profile = dict(line_bot_api.get_profile(event.source.user_id))
        display = profile.get('display_name') or 'NA'
        picture_url = profile.get('picture_url')
        # 將使用者資料更新，使用 merge=True 避免覆蓋現有資料
        collection.document(event.source.user_id).set({'display_name':display} | {'picture_url': picture_url}, merge=True) #
        #
        line_bot_api.reply_message_with_http_info(
            ReplyMessageRequest(
                reply_token=event.reply_token,
                #messages=[TextMessage(text=retext)]
                messages=messages
            )
        )
        for stock_codes in stock_codes_list:
            if stock_codes in all_stock:
             checktime(stock_codes, user_id)   #執行紀錄股票查詢計次的函式


#加入的紀錄程式
@handler.add(FollowEvent)
def handle_message(event):
    print(event.source.user_id)

    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        profile = dict(line_bot_api.get_profile(event.source.user_id))
        display = profile.get('display_name') or 'NA'
        welcome = f'Welcome {display}'

        collection.document(event.source.user_id).set(profile | {'follow': time.strftime('%Y/%m/%d-%H:%M:%S')}, merge=True)

        line_bot_api.reply_message_with_http_info(
            ReplyMessageRequest(
                reply_token=event.reply_token,
                messages=[TextMessage(text=welcome)]
            )
        )

#退出的紀錄程式
@handler.add(UnfollowEvent)
def handle_message(event):
    print(event.source.user_id)

    with ApiClient(configuration) as api_client:
        line_bot_api = MessagingApi(api_client)
        collection.document(event.source.user_id).update({'unfollow': time.strftime('%Y/%m/%d-%H:%M:%S')})


#首頁訊息，測試是否上線
@app.route("/")
def index():
    return "<h1>你看不見我</h1>"




if __name__ == "__main__":
    app.run(host="0.0.0.0",port=6880, debug=True)
