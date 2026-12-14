# Asistente de viajes con Strands Agents SDK y Amazon Bedrock

## Qué es Strands

**Strands Agents SDK** es un framework de código abierto para construir agentes de inteligencia artificial. Permite combinar un modelo de lenguaje, instrucciones de comportamiento y herramientas que la aplicación puede ejecutar, como funciones de Python o consultas a servicios externos. El modelo interpreta la petición y decide si necesita una herramienta. Strands ejecuta la herramienta solicitada y devuelve el resultado al modelo para que pueda continuar o redactar la respuesta. En este proyecto, el agente se construye en Python, se ejecuta en AWS Lambda y utiliza Amazon Nova Lite a través de Bedrock. [Ciclo de ejecución de Strands](https://strandsagents.com/latest/documentation/docs/user-guide/concepts/agents/agent-loop/)

## Planteamiento y objetivo

El laboratorio de AWS Skill Builder propone construir un asistente de viajes que interprete preguntas en lenguaje natural y consulte herramientas para responderlas. El punto de partida es una búsqueda básica de vuelos. Sobre ese agente se incorporan pronósticos mediante una API externa, memoria de conversación y recuperación de información desde una base de conocimiento. El laboratorio utiliza AWS Lambda para ejecutar el agente y AWS SAM para empaquetarlo y desplegarlo. [Laboratorio original en AWS Skill Builder](https://skillbuilder.aws/learn/67MD75ZGP3/lab-tutorial-create-advanced-ai-agents-with-strands-sdk-and-amazon-bedrock-beta/CP19X7295S) · [Descripción pública del laboratorio](https://www.classcentral.com/course/aws-skill-builder-lab-tutorial-create-advanced-ai-agents-with-strands-sdk-and-amazon-bedrock-beta-576024)

La solución de este repositorio aplica ese planteamiento a consultas sobre vuelos, pronósticos y operadores turísticos. El objetivo es demostrar cómo un modelo generativo decide cuándo solicitar datos, cómo se ejecutan esas consultas desde Python y cómo se conserva el contexto entre invocaciones de Lambda. El catálogo de Seattle permite observar este flujo con una pregunta como «¿Qué operadores ofrecen actividades acuáticas en Seattle?».

## Implementación del agente

En [`src/lambda_function.py`](src/lambda_function.py) se crea una instancia de `Agent` por invocación con el modelo, el historial y las herramientas disponibles. Las instrucciones sobre el comportamiento del asistente se mantienen en [`src/travel_agent_prompt.py`](src/travel_agent_prompt.py).

El modelo es **Amazon Nova Lite**, disponible en Amazon Bedrock mediante el perfil de inferencia `us.amazon.nova-lite-v1:0`. Strands envía a Bedrock las instrucciones, los mensajes y las descripciones de las herramientas. Nova Lite interpreta la consulta y devuelve una respuesta o solicita una herramienta con sus argumentos. Strands ejecuta esa herramienta en Lambda y entrega el resultado al modelo, que lo incorpora al redactar su respuesta. Las llamadas a AWS usan el rol de ejecución de la función. [Proveedor de Bedrock en Strands](https://strandsagents.com/docs/user-guide/sdk/model-providers/amazon-bedrock/) · [Ficha de Amazon Nova Lite](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-lite.html)

| Herramienta | Uso en el proyecto |
| --- | --- |
| `flight_search` | Busca en un diccionario de Python con aerolíneas de ejemplo para Atlanta, Seattle y Nueva York. |
| `http_request` | Permite obtener el pronóstico del National Weather Service. Las instrucciones guían al agente para consultar los datos de la ubicación y, a partir de ellos, la URL del pronóstico. |
| `retrieve` | Consulta una base de conocimiento de Bedrock para recuperar fragmentos del catálogo de operadores y actividades en Seattle. |

### Memoria de conversación y recuperación de documentos

Lambda recibe una pregunta en `prompt` y un identificador en `user.session_id`. Antes de ejecutar el agente, busca el historial en la tabla `agent-sessions`, cuya clave primaria es `sessionID`. El atributo `messages` guarda el historial como texto JSON. Lambda carga esos mensajes en el agente y, al terminar, guarda la conversación actualizada y devuelve la respuesta de texto. Así, una pregunta posterior con el mismo identificador puede hacer referencia a datos del turno anterior. [Implementación del historial y del handler](src/lambda_function.py)

El **RAG** (*generación aumentada por recuperación*) aporta información documental. Cuando el agente solicita `retrieve`, la herramienta envía el texto de búsqueda a la API `Retrieve` de Bedrock y devuelve los fragmentos encontrados. Nova Lite puede usar ese contenido para describir, por ejemplo, qué operadores ofrecen recorridos marítimos. [`seattletouroperators.txt`](seattletouroperators.txt) contiene el catálogo de ejemplo. Para que Bedrock lo encuentre, el archivo debe estar incorporado a una fuente de datos sincronizada de la base de conocimiento. [API Retrieve de Bedrock](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_agent-runtime_Retrieve.html) · [Ingestión de documentos en Bedrock](https://docs.aws.amazon.com/bedrock/latest/userguide/kb-how-data.html)

DynamoDB aporta los turnos anteriores de una conversación y la base de conocimiento aporta los documentos de referencia. Lambda conecta ambas fuentes con el agente. Por ejemplo, el historial permite interpretar «¿Cuál de esos ofrece avistamiento de ballenas?», mientras que el catálogo aporta la información para contestar.

### Arquitectura

![Arquitectura del asistente de viajes. El usuario invoca Lambda, que ejecuta el agente Strands y guarda el historial en DynamoDB. El agente usa Nova Lite en Bedrock y puede consultar el catálogo de vuelos, el pronóstico y la base de conocimiento.](Strands.png)

[Diagrama editable en draw.io](Strands.drawio)

## Configuración de AWS

**AWS SAM** (*Serverless Application Model*) define la infraestructura como código. En [`template.yaml`](template.yaml), `Transform` indica a CloudFormation que interprete los recursos de SAM. La sección `Globals` define el entorno de Lambda con Python 3.14, 512 MB de memoria y un tiempo máximo de ejecución de 300 segundos. `Resources` declara la función y la tabla DynamoDB, y `Outputs` expone el ARN de la función. [Funcionamiento de AWS SAM](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/what-is-sam-overview.html)

La función usa `CodeUri: src/` y `Handler: lambda_function.handler`. SAM empaqueta el código junto con las dependencias de [`src/requirements.txt`](src/requirements.txt). [`samconfig.toml`](samconfig.toml) establece el stack `strands-travel-agent-stack`, la región `us-east-1` y la confirmación previa a la aplicación de cambios. La aplicación se consume mediante una invocación directa de Lambda con el evento JSON del agente.

### Parámetro de la base de conocimiento

`KnowledgeBaseId` es un parámetro de CloudFormation de tipo `String`. Al desplegar, se proporciona el ID de una base ya creada. La expresión `KNOWLEDGE_BASE_ID: !Ref KnowledgeBaseId` coloca ese valor en el entorno de Lambda. La herramienta `retrieve` lo lee con `os.environ["KNOWLEDGE_BASE_ID"]` antes de llamar a Bedrock con `boto3`. El mismo código puede apuntar a bases distintas según el valor que reciba el stack.

La variable `SESSIONS_TABLE` se obtiene con `!Ref SessionsTable`. En ese caso, la referencia apunta a un recurso de la plantilla y resuelve el nombre de la tabla. Los identificadores indican qué recursos usar. El rol IAM de Lambda concede el acceso a Bedrock y DynamoDB. [Referencia de tablas SAM](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/sam-resource-simpletable.html#sam-simpletable-return-values) · [Roles de ejecución de Lambda](https://docs.aws.amazon.com/lambda/latest/dg/lambda-intro-execution-role.html)

## Adaptaciones respecto a la guía

El repositorio conserva la progresión descrita por Skill Builder. La primera versión definió el agente y la búsqueda de vuelos. Después se añadió el pronóstico mediante HTTP, se guardaron los mensajes por sesión y se incorporó la recuperación documental. Las siguientes decisiones corresponden al código de esta entrega:

| Aspecto | Decisión en este repositorio |
| --- | --- |
| Memoria de conversación | El laboratorio propone conservar el contexto. Aquí se implementó la lectura y escritura del historial con `get_item` y `put_item` de DynamoDB. El manejo de la sesión queda explícito en el código de Lambda y la tabla se aprovisiona desde SAM. |
| Configuración de RAG | La versión previa del repositorio dejaba vacía la variable `KNOWLEDGE_BASE_ID`. La implementación final la vincula a un parámetro del stack y mantiene el aprovisionamiento y la sincronización de la base fuera de la plantilla de la aplicación. |
| Compatibilidad de las herramientas | Durante la implementación, el import de `retrieve` desde `strands.vended_tools` provocó un error al cargar Lambda. Se conservó el nombre de la herramienta y se implementó como una función local decorada con `@tool` que llama a Bedrock mediante `boto3`. `http_request` se importa desde su módulo en Strands. |
| Estructura del código | El prompt de sistema se separó de la lógica de ejecución. El catálogo, las dependencias, la infraestructura y los parámetros de despliegue tienen sus propios archivos dentro del repositorio. |

Como referencia técnica complementaria, el taller público de AWS sobre flujos de agentes documenta un asistente de viajes similar. En esa variante, el historial se maneja en S3 con `S3SessionManager` y el ID de la base se registra en las variables de Lambda. En esta entrega, la persistencia usa DynamoDB y CloudFormation asigna el ID al desplegar. [Taller relacionado en AWS Workshop Studio](https://catalog.workshops.aws/workshops/eb18d538-bf1f-49b9-9747-c474953deee1/en-US/lab2-strands) · [Recorrido público del taller relacionado](https://dev.classmethod.jp/articles/ai-agent-workshop/)

## Strands y los servicios de agentes administrados

El **alojamiento** define dónde se ejecuta el agente y cómo se administran la capacidad y el aislamiento. La **orquestación** coordina las llamadas al modelo y a las herramientas dentro de cada turno. AWS ofrece distintos grados de gestión para estas dos responsabilidades.

| Enfoque | Qué define el equipo | Qué gestiona AWS |
| --- | --- | --- |
| **Strands en Lambda**, como en este proyecto | El equipo define el modelo, el prompt, las herramientas Python y la persistencia del historial en DynamoDB. El SDK coordina el ciclo dentro del código que se empaqueta y despliega. | Lambda ejecuta la función y Bedrock sirve el modelo. |
| **AgentCore Runtime con un agente propio** | El equipo lleva el código de su agente, que puede seguir usando Strands, y controla cómo se conectan el modelo, las herramientas y la memoria. | Runtime aloja el agente, escala su ejecución y aísla sus sesiones. |
| **Orquestación administrada de AgentCore (harness)** | El equipo configura el modelo, las instrucciones, las herramientas y la memoria. Las integraciones específicas, como el catálogo de viajes, siguen requiriendo que el equipo aporte la herramienta o conecte su fuente. | AgentCore aloja el agente y ejecuta el ciclo que alterna entre el modelo y las herramientas. |

Por ejemplo, si se alojara este asistente en AgentCore Runtime, el equipo podría conservar la función Python `retrieve` y el manejo de sesiones del proyecto. Con el *harness* administrado, el equipo configuraría la búsqueda de operadores como una herramienta disponible y AWS coordinaría cuándo ejecutarla a partir de las solicitudes del modelo. [Diferencias entre AgentCore Runtime y su orquestación administrada](https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/harness-vs-runtime.html)
