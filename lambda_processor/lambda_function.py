import json
import boto3
import os
import time
from datetime import datetime

dynamodb = boto3.resource('dynamodb', region_name=os.environ.get('AWS_REGION', 'us-east-1'))
sns = boto3.client('sns', region_name=os.environ.get('AWS_REGION', 'us-east-1'))

TABLE_NAME = os.environ.get('DYNAMODB_TABLE', 'orders')
SNS_TOPIC_ARN = os.environ.get('SNS_TOPIC_ARN', '')


def lambda_handler(event, context):
    """
    Disparada por SQS. Cada record contiene el mensaje enviado por EventBridge.
    """
    for record in event.get('Records', []):
        try:
            # El body del record SQS contiene el evento de EventBridge
            sqs_body = json.loads(record['body'])

            # EventBridge envuelve el detalle en 'detail'
            detail = sqs_body.get('detail', sqs_body)
            order_id = detail.get('orderId')
            customer_name = detail.get('customerName', 'Cliente')

            if not order_id:
                print(f"[WARN] Mensaje sin orderId: {record['body']}")
                continue

            process_order(order_id, customer_name)

        except Exception as e:
            print(f"[ERROR] Error procesando record: {e}")
            raise  # Reintenta (SQS lo devuelve a la cola o a la DLQ)


def process_order(order_id, customer_name):
    time.sleep(10)
    table = dynamodb.Table(TABLE_NAME)

    # Actualizar estado a PROCESSED
    table.update_item(
        Key={'orderId': order_id},
        UpdateExpression='SET #s = :s, updatedAt = :u',
        ExpressionAttributeNames={'#s': 'status'},
        ExpressionAttributeValues={
            ':s': 'PROCESSED',
            ':u': datetime.utcnow().isoformat(),
        }
    )

    print(f"[INFO] Pedido {order_id} procesado correctamente")

    # Enviar email de confirmación por SNS
    if SNS_TOPIC_ARN:
        sns.publish(
            TopicArn=SNS_TOPIC_ARN,
            Subject=f'✅ Pedido {order_id} confirmado',
            Message=(
                f'Hola {customer_name},\n\n'
                f'Tu pedido con ID {order_id} ha sido procesado correctamente.\n\n'
                f'¡Gracias por tu compra!\n\n'
                f'— Tienda Online'
            )
        )
        print(f"[INFO] Email de confirmación enviado para pedido {order_id}")
    else:
        print("[WARN] SNS_TOPIC_ARN no configurado, email no enviado")
