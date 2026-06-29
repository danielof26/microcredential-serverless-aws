import json
import boto3
import uuid
import os
from datetime import datetime

dynamodb = boto3.resource('dynamodb', region_name=os.environ.get('AWS_REGION', 'us-east-1'))
eventbridge = boto3.client('events', region_name=os.environ.get('AWS_REGION', 'us-east-1'))

TABLE_NAME = os.environ.get('DYNAMODB_TABLE', 'orders')
EVENT_BUS_NAME = os.environ.get('EVENT_BUS_NAME', 'orders-bus')


def lambda_handler(event, context):
    http_method = event.get('requestContext', {}).get('http', {}).get('method') or event.get('httpMethod', '')
    path = event.get('rawPath') or event.get('path', '')

    if http_method == 'POST' and path == '/orders':
        return create_order(event)
    elif http_method == 'GET' and path.startswith('/orders/'):
        order_id = path.split('/')[-1]
        return get_order(order_id)
    else:
        return response(404, {'error': 'Ruta no encontrada'})


def create_order(event):
    try:
        body = json.loads(event.get('body', '{}'))
    except Exception:
        return response(400, {'error': 'Body inválido'})

    order_id = str(uuid.uuid4())
    now = datetime.utcnow().isoformat()

    item = {
        'orderId': order_id,
        'customerName': body.get('customerName', 'Cliente desconocido'),
        'items': body.get('items', []),
        'status': 'PENDING',
        'createdAt': now,
        'updatedAt': now,
    }

    # Guardar en DynamoDB
    table = dynamodb.Table(TABLE_NAME)
    table.put_item(Item=item)

    # Publicar evento en EventBridge
    eventbridge.put_events(
        Entries=[
            {
                'Source': 'tienda.orders',
                'DetailType': 'OrderCreated',
                'Detail': json.dumps({'orderId': order_id, 'customerName': item['customerName']}),
                'EventBusName': EVENT_BUS_NAME,
            }
        ]
    )

    return response(201, {'message': 'Pedido creado', 'orderId': order_id, 'status': 'PENDING'})


def get_order(order_id):
    table = dynamodb.Table(TABLE_NAME)
    result = table.get_item(Key={'orderId': order_id})
    item = result.get('Item')

    if not item:
        return response(404, {'error': 'Pedido no encontrado'})

    return response(200, item)


def response(status_code, body):
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
        },
        'body': json.dumps(body, default=str),
    }
