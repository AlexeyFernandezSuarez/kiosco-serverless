"""Stack del API: Lambda (Flask + Mangum) y API Gateway HTTP.

Se mantiene separado del stack de datos para poder desplegar el API sin tocar la
tabla ni los buckets. La función lee el nombre de la tabla y de los buckets desde
el stack de datos, así que no hay nombres duplicados a mano.
"""

from __future__ import annotations

from pathlib import Path

import aws_cdk as cdk
from aws_cdk import CfnOutput, Duration, RemovalPolicy, Stack
from aws_cdk import aws_apigatewayv2 as apigwv2
from aws_cdk import aws_apigatewayv2_integrations as integrations
from aws_cdk import aws_cloudfront as cloudfront
from aws_cdk import aws_cloudfront_origins as origins
from aws_cdk import aws_lambda as lambda_
from aws_cdk import aws_logs as logs
from aws_cdk import aws_secretsmanager as secrets
from constructs import Construct
from stacks.data_stack import KioscoDataStack

LAMBDA_ZIP = Path(__file__).resolve().parent.parent.parent / "lambda.zip"


class KioscoApiStack(Stack):
    """API HTTP que sirve la aplicación Flask."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        *,
        data: KioscoDataStack,
        **kwargs: object,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        if not LAMBDA_ZIP.exists():
            raise FileNotFoundError(
                "Falta lambda.zip. Ejecutá `python scripts/build_lambda.py` antes de sintetizar."
            )

        # La SECRET_KEY no se escribe en el repositorio ni en el template: se genera
        # en Secrets Manager y CloudFormation la resuelve al desplegar.
        secret_key = secrets.Secret(
            self,
            "SecretKey",
            description="Clave de firma de sesión y CSRF del kiosco",
            generate_secret_string=secrets.SecretStringGenerator(
                password_length=48,
                exclude_punctuation=True,
            ),
        )

        # El log group se crea explícitamente para que quede etiquetado y entre al
        # Grupo de Recursos. Con `log_retention` CloudFormation lo crea por detrás y
        # se escapa de la agrupación (además esa opción está deprecada).
        log_group = logs.LogGroup(
            self,
            "AppLogs",
            log_group_name="/aws/lambda/kiosco-api",
            retention=logs.RetentionDays.TWO_WEEKS,
            removal_policy=RemovalPolicy.DESTROY,
        )

        app_function = lambda_.Function(
            self,
            "App",
            function_name="kiosco-api",
            runtime=lambda_.Runtime.PYTHON_3_12,
            architecture=lambda_.Architecture.X86_64,
            handler="app.handler.handler",
            code=lambda_.Code.from_asset(str(LAMBDA_ZIP)),
            memory_size=512,
            timeout=Duration.seconds(29),
            environment={
                "SECRET_KEY": secret_key.secret_value.unsafe_unwrap(),
                "TABLE_NAME": data.table.table_name,
                "LAKE_BUCKET": data.lake_bucket.bucket_name,
                "STATIC_BUCKET": data.static_bucket.bucket_name,
                "SESSION_COOKIE_SECURE": "true",
                "CSRF_ENABLED": "true",
            },
            log_group=log_group,
            description="Flask + Mangum: inventario y ventas del kiosco",
        )

        data.table.grant_read_write_data(app_function)
        data.lake_bucket.grant_read(app_function)

        http_api = apigwv2.HttpApi(
            self,
            "HttpApi",
            description="Kiosco Serverless — API HTTP",
            create_default_stage=True,
            default_integration=integrations.HttpLambdaIntegration(
                "DefaultIntegration", app_function
            ),
        )

        CfnOutput(self, "ApiUrl", value=http_api.api_endpoint, description="URL directa del API")
        CfnOutput(self, "FunctionName", value=app_function.function_name)

        # CloudFront delante del API: dominio propio en el borde, TLS y un solo
        # origen público. La caché se desactiva porque todo pasa por sesión.
        distribution = cloudfront.Distribution(
            self,
            "Cdn",
            comment="Kiosco Serverless — CDN del API",
            default_behavior=cloudfront.BehaviorOptions(
                origin=origins.HttpOrigin(
                    cdk.Fn.select(1, cdk.Fn.split("://", http_api.api_endpoint)),
                    protocol_policy=cloudfront.OriginProtocolPolicy.HTTPS_ONLY,
                ),
                viewer_protocol_policy=cloudfront.ViewerProtocolPolicy.REDIRECT_TO_HTTPS,
                allowed_methods=cloudfront.AllowedMethods.ALLOW_ALL,
                cache_policy=cloudfront.CachePolicy.CACHING_DISABLED,
                origin_request_policy=cloudfront.OriginRequestPolicy.ALL_VIEWER_EXCEPT_HOST_HEADER,
                response_headers_policy=cloudfront.ResponseHeadersPolicy(
                    self,
                    "Headers",
                    security_headers_behavior=cloudfront.ResponseSecurityHeadersBehavior(
                        strict_transport_security=cloudfront.ResponseHeadersStrictTransportSecurity(
                            access_control_max_age=Duration.days(365),
                            include_subdomains=True,
                            override=True,
                        ),
                        content_type_options=cloudfront.ResponseHeadersContentTypeOptions(
                            override=True
                        ),
                        frame_options=cloudfront.ResponseHeadersFrameOptions(
                            frame_option=cloudfront.HeadersFrameOption.DENY,
                            override=True,
                        ),
                        referrer_policy=cloudfront.ResponseHeadersReferrerPolicy(
                            referrer_policy=cloudfront.HeadersReferrerPolicy.STRICT_ORIGIN_WHEN_CROSS_ORIGIN,
                            override=True,
                        ),
                    ),
                ),
            ),
        )

        CfnOutput(
            self,
            "CdnUrl",
            value=f"https://{distribution.distribution_domain_name}",
            description="URL pública de la demo (CloudFront)",
        )
