package com.nexusops.ledger.controller;

import com.nexusops.ledger.dto.OrderRequest;
import com.nexusops.ledger.event.MarketplaceEvent;
import com.nexusops.ledger.model.Account;
import com.nexusops.ledger.model.Inventory;
import com.nexusops.ledger.model.OrderTicket;
import com.nexusops.ledger.repository.AccountRepository;
import com.nexusops.ledger.repository.InventoryRepository;
import com.nexusops.ledger.repository.OperationsAuditRepository;
import com.nexusops.ledger.repository.OrderTicketRepository;
import com.nexusops.ledger.service.KafkaEventPublisher;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;

import java.math.BigDecimal;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class LedgerControllerTest {

    @Mock private AccountRepository accountRepository;
    @Mock private InventoryRepository inventoryRepository;
    @Mock private OrderTicketRepository orderTicketRepository;
    @Mock private OperationsAuditRepository operationsAuditRepository;
    @Mock private KafkaEventPublisher kafkaEventPublisher;

    private LedgerController controller;
    private Account account;
    private Inventory inventory;

    @BeforeEach
    void setUp() {
        controller = new LedgerController(accountRepository, inventoryRepository,
                orderTicketRepository, operationsAuditRepository, kafkaEventPublisher);

        account = Account.builder()
                .email("vip@example.com").name("Vip")
                .creditBalance(new BigDecimal("500.00")).lifetimeValue(new BigDecimal("1000.00"))
                .loyaltyTier("VIP").churnRiskScore(0.4)
                .build();
        inventory = Inventory.builder()
                .sku("SKU-1").productName("Widget")
                .stockLevel(10).retailPrice(new BigDecimal("25.00"))
                .build();
    }

    private void givenAccountAndInventory() {
        when(accountRepository.findByEmail("vip@example.com")).thenReturn(Optional.of(account));
        when(inventoryRepository.findBySku("SKU-1")).thenReturn(Optional.of(inventory));
    }

    @Test
    void placeOrderUpdatesStockAndCreditAndPublishesEvent() {
        givenAccountAndInventory();

        ResponseEntity<?> response = controller.placeOrder(new OrderRequest("vip@example.com", "SKU-1", 4));

        assertEquals(HttpStatus.OK, response.getStatusCode());
        assertEquals(6, inventory.getStockLevel());
        assertEquals(new BigDecimal("400.00"), account.getCreditBalance());
        assertEquals(new BigDecimal("1100.00"), account.getLifetimeValue());

        OrderTicket ticket = (OrderTicket) response.getBody();
        assertEquals("PLACED", ticket.getOrderStatus());
        assertEquals(new BigDecimal("100.00"), ticket.getTotalAmount());

        ArgumentCaptor<MarketplaceEvent> event = ArgumentCaptor.forClass(MarketplaceEvent.class);
        verify(kafkaEventPublisher).publishEvent(eq("marketplace-events"), event.capture());
        assertEquals("ORDER_PLACED", event.getValue().getEventType());
        verify(orderTicketRepository).save(any(OrderTicket.class));
    }

    @Test
    void placeOrderRejectsInsufficientStockWithoutSideEffects() {
        givenAccountAndInventory();

        ResponseEntity<?> response = controller.placeOrder(new OrderRequest("vip@example.com", "SKU-1", 11));

        assertEquals(HttpStatus.BAD_REQUEST, response.getStatusCode());
        assertTrue(String.valueOf(response.getBody()).contains("Insufficient stock"));
        assertEquals(10, inventory.getStockLevel());
        verify(orderTicketRepository, never()).save(any());
        verify(kafkaEventPublisher, never()).publishEvent(any(), any());
    }

    @Test
    void placeOrderRejectsInsufficientCreditWithoutSideEffects() {
        account.setCreditBalance(new BigDecimal("10.00"));
        givenAccountAndInventory();

        ResponseEntity<?> response = controller.placeOrder(new OrderRequest("vip@example.com", "SKU-1", 1));

        assertEquals(HttpStatus.BAD_REQUEST, response.getStatusCode());
        assertTrue(String.valueOf(response.getBody()).contains("Insufficient credit"));
        assertEquals(new BigDecimal("10.00"), account.getCreditBalance());
        verify(kafkaEventPublisher, never()).publishEvent(any(), any());
    }

    @Test
    void placeOrderFailsForUnknownAccount() {
        when(accountRepository.findByEmail("nobody@example.com")).thenReturn(Optional.empty());

        assertThrows(IllegalArgumentException.class,
                () -> controller.placeOrder(new OrderRequest("nobody@example.com", "SKU-1", 1)));
        verify(orderTicketRepository, never()).save(any());
    }
}
