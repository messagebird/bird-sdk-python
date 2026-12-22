from bird._base_client import AsyncAPIClient, SyncAPIClient
from bird.resources.esim_orders_batches_gen import AsyncEsimOrdersBatches, EsimOrdersBatches
from bird.resources.esim_orders_gen import AsyncEsimOrdersBase, EsimOrdersBase


class EsimOrders(EsimOrdersBase):
    def __init__(self, client: SyncAPIClient) -> None:
        super().__init__(client)
        self.batches = EsimOrdersBatches(client)


class AsyncEsimOrders(AsyncEsimOrdersBase):
    def __init__(self, client: AsyncAPIClient) -> None:
        super().__init__(client)
        self.batches = AsyncEsimOrdersBatches(client)
