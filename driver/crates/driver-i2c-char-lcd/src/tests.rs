extern crate std;

use std::vec::Vec;

use embedded_hal::i2c::{Error, ErrorKind, ErrorType, Operation};

#[cfg(not(feature = "async"))]
use crate::{Aip31068, Direction, Mcp23008, Pcf8574, Pcf8574Dual, St7032i, St7032iConfig};
use crate::{CharLcd, ControllerTarget, DisplayError, DisplaySize};

#[derive(Debug, Clone, Copy, Eq, PartialEq)]
struct MockI2cError(ErrorKind);

impl Error for MockI2cError {
    fn kind(&self) -> ErrorKind { self.0 }
}

#[derive(Debug, Default, Eq, PartialEq)]
struct MockI2c {
    writes: Vec<(u8, Vec<u8>)>,
    fail_with: Option<ErrorKind>,
}

#[cfg(not(feature = "async"))]
impl MockI2c {
    fn failing(kind: ErrorKind) -> Self {
        Self {
            writes: Vec::new(),
            fail_with: Some(kind),
        }
    }
}

impl ErrorType for MockI2c {
    type Error = MockI2cError;
}

#[cfg(not(feature = "async"))]
impl embedded_hal::i2c::I2c for MockI2c {
    fn transaction(
        &mut self,
        address: u8,
        operations: &mut [Operation<'_>],
    ) -> Result<(), Self::Error> {
        if let Some(kind) = self.fail_with {
            return Err(MockI2cError(kind));
        }
        for op in operations {
            if let Operation::Write(bytes) = op {
                self.writes.push((address, bytes.to_vec()));
            }
        }
        Ok(())
    }
}

#[cfg(feature = "async")]
impl embedded_hal_async::i2c::I2c for MockI2c {
    async fn transaction(
        &mut self,
        address: u8,
        operations: &mut [Operation<'_>],
    ) -> Result<(), Self::Error> {
        if let Some(kind) = self.fail_with {
            return Err(MockI2cError(kind));
        }
        for op in operations {
            if let Operation::Write(bytes) = op {
                self.writes.push((address, bytes.to_vec()));
            }
        }
        Ok(())
    }
}

#[derive(Debug, Default, Eq, PartialEq)]
struct MockDelay {
    delays_us: Vec<u32>,
}

#[cfg(not(feature = "async"))]
impl embedded_hal::delay::DelayNs for MockDelay {
    fn delay_ns(&mut self, ns: u32) { self.delays_us.push(ns.div_ceil(1_000)); }

    fn delay_us(&mut self, us: u32) { self.delays_us.push(us); }

    fn delay_ms(&mut self, ms: u32) { self.delays_us.push(ms.saturating_mul(1_000)); }
}

#[cfg(feature = "async")]
impl embedded_hal_async::delay::DelayNs for MockDelay {
    async fn delay_ns(&mut self, ns: u32) { self.delays_us.push(ns.div_ceil(1_000)); }

    async fn delay_us(&mut self, us: u32) { self.delays_us.push(us); }

    async fn delay_ms(&mut self, ms: u32) { self.delays_us.push(ms.saturating_mul(1_000)); }
}

#[cfg(feature = "async")]
fn block_on<F>(fut: F) -> F::Output
where
    F: core::future::Future,
{
    use core::pin::pin;
    use core::task::{Context, Poll, RawWaker, RawWakerVTable, Waker};

    const VTABLE: RawWakerVTable = RawWakerVTable::new(
        |_| RawWaker::new(core::ptr::null(), &VTABLE),
        |_| {},
        |_| {},
        |_| {},
    );
    let waker = unsafe { Waker::from_raw(RawWaker::new(core::ptr::null(), &VTABLE)) };
    let mut cx = Context::from_waker(&waker);
    let mut fut = pin!(fut);
    loop {
        match fut.as_mut().poll(&mut cx) {
            Poll::Ready(out) => return out,
            Poll::Pending => {}
        }
    }
}

#[cfg(not(feature = "async"))]
fn decode_4bit_stream(
    writes: &[(u8, Vec<u8>)],
    en_mask: u8,
    rs_mask: u8,
    data_shift: u8,
) -> Vec<(bool, u8)> {
    let mut nibbles = Vec::new();
    for (_, bytes) in writes {
        let b = *bytes.last().unwrap();
        if (b & en_mask) != 0 {
            let rs = (b & rs_mask) != 0;
            let nib = (b >> data_shift) & 0x0F;
            nibbles.push((rs, nib));
        }
    }
    nibbles
        .as_chunks::<2>()
        .0
        .iter()
        .map(|pair| (pair[0].0, (pair[0].1 << 4) | pair[1].1))
        .collect()
}

#[test]
fn display_size_ddram_addresses() {
    assert_eq!(
        DisplaySize::Lcd16x2.ddram_addr(0, 0),
        Ok((ControllerTarget::Primary, 0x00))
    );
    assert_eq!(
        DisplaySize::Lcd16x2.ddram_addr(5, 1),
        Ok((ControllerTarget::Primary, 0x45))
    );
    assert_eq!(
        DisplaySize::Lcd16x4.ddram_addr(3, 2),
        Ok((ControllerTarget::Primary, 0x13))
    );
    assert_eq!(
        DisplaySize::Lcd16x4.ddram_addr(3, 3),
        Ok((ControllerTarget::Primary, 0x53))
    );
    assert_eq!(
        DisplaySize::Lcd20x4.ddram_addr(1, 2),
        Ok((ControllerTarget::Primary, 0x15))
    );
    assert_eq!(
        DisplaySize::Lcd20x4.ddram_addr(1, 3),
        Ok((ControllerTarget::Primary, 0x55))
    );
    assert_eq!(
        DisplaySize::Lcd40x4.ddram_addr(2, 2),
        Ok((ControllerTarget::Secondary, 0x02))
    );
    assert_eq!(
        DisplaySize::Lcd40x4.ddram_addr(2, 3),
        Ok((ControllerTarget::Secondary, 0x42))
    );
    assert_eq!(
        DisplaySize::Lcd16x2.ddram_addr(16, 0),
        Err(DisplayError::OutOfBounds {
            col: 16,
            row: 0,
            cols: 16,
            rows: 2,
        })
    );
    assert_eq!(
        DisplaySize::Lcd16x2.ddram_addr(0, 2),
        Err(DisplayError::OutOfBounds {
            col: 0,
            row: 2,
            cols: 16,
            rows: 2,
        })
    );
}

#[cfg(not(feature = "async"))]
#[test]
fn pcf8574_init_write_fmt_and_errors() {
    use core::fmt::Write;

    let mut lcd = CharLcd::new_pcf8574(
        MockI2c::default(),
        DisplaySize::Lcd16x2,
        MockDelay::default(),
    );
    lcd.init().unwrap();
    lcd.set_backlight(false).unwrap();
    lcd.set_cursor_visible(true).unwrap();
    lcd.set_cursor_blink(true).unwrap();
    lcd.set_display(false).unwrap();
    lcd.set_entry_mode(Direction::Left, true).unwrap();
    lcd.set_cursor(2, 1).unwrap();
    write!(lcd, "Hi").unwrap();
    lcd.create_char(0, &[0x1F; 8]).unwrap();
    assert_eq!(
        lcd.create_char(8, &[0; 8]),
        Err(DisplayError::InvalidCustomCharSlot { slot: 8 })
    );

    let (transport, _) = lcd.destroy();
    let i2c = transport.destroy();
    assert!(
        i2c.writes
            .iter()
            .all(|(addr, _)| *addr == Pcf8574::<MockI2c>::DEFAULT_ADDRESS)
    );

    // After the 4-nibble reset sequence (1 idle + 4*2 = 9 writes), decode 4-bit
    // commands/data. Note: set_backlight(false) writes 1 raw byte, so check the
    // writes before set_backlight:
    let init_decoded = decode_4bit_stream(&i2c.writes[9..29], 0x04, 0x01, 4);
    assert_eq!(
        init_decoded,
        std::vec![
            (false, 0x28), // Function set: 4-bit, 2-line
            (false, 0x08), // Display off
            (false, 0x01), // Clear
            (false, 0x06), // Entry mode: increment
            (false, 0x0C), // Display on
        ]
    );

    // Backlight off write should be [0x00].
    assert_eq!(i2c.writes[29].1, std::vec![0x00]);

    // Subsequent commands with backlight=false: cursor on (0x0E), blink on
    // (0x0F), display off (0x0B), entry mode (0x05), cursor (2,1 -> 0xC2), 'H',
    // 'i', CGRAM 0x40, 8 bytes, DDRAM 0x80.
    let rest_decoded = decode_4bit_stream(&i2c.writes[30..], 0x04, 0x01, 4);
    assert_eq!(
        rest_decoded,
        std::vec![
            (false, 0x0E),
            (false, 0x0F),
            (false, 0x0B),
            (false, 0x05),
            (false, 0xC2),
            (true, b'H'),
            (true, b'i'),
            (false, 0x40),
            (true, 0x1F),
            (true, 0x1F),
            (true, 0x1F),
            (true, 0x1F),
            (true, 0x1F),
            (true, 0x1F),
            (true, 0x1F),
            (true, 0x1F),
            (false, 0x80),
        ]
    );

    // Dual-controller geometry on single-controller PCF8574 must fail.
    let mut unsupported = CharLcd::new_pcf8574(
        MockI2c::default(),
        DisplaySize::Lcd40x4,
        MockDelay::default(),
    );
    assert_eq!(
        unsupported.init(),
        Err(DisplayError::UnsupportedGeometry { cols: 40, rows: 4 })
    );

    // I2C error propagation.
    let mut failing = CharLcd::new_pcf8574(
        MockI2c::failing(ErrorKind::Bus),
        DisplaySize::Lcd16x2,
        MockDelay::default(),
    );
    assert_eq!(failing.init(), Err(DisplayError::I2cWrite(ErrorKind::Bus)));
}

#[cfg(not(feature = "async"))]
#[test]
fn pcf8574_dual_routes_controllers() {
    let mut lcd = CharLcd::new_pcf8574_dual(
        MockI2c::default(),
        DisplaySize::Lcd40x4,
        MockDelay::default(),
    );
    lcd.init().unwrap();
    lcd.set_cursor(1, 0).unwrap().write_str("A").unwrap();
    lcd.set_cursor(2, 2).unwrap().write_str("B").unwrap();
    lcd.clear().unwrap();

    let (transport, _) = lcd.destroy();
    let i2c = transport.destroy();
    assert!(
        i2c.writes
            .iter()
            .all(|(addr, _)| *addr == Pcf8574Dual::<MockI2c>::DEFAULT_ADDRESS)
    );

    // E1 = 0x04 (Primary), E2 = 0x02 (Secondary).
    // Check that 'A' strobed E1 and 'B' strobed E2.
    let e1_data = decode_4bit_stream(&i2c.writes, 0x04, 0x01, 4);
    let e2_data = decode_4bit_stream(&i2c.writes, 0x02, 0x01, 4);
    assert!(e1_data.contains(&(false, 0x81)));
    assert!(e1_data.contains(&(true, b'A')));
    assert!(!e1_data.contains(&(true, b'B')));

    assert!(e2_data.contains(&(false, 0x82)));
    assert!(e2_data.contains(&(true, b'B')));
    assert!(!e2_data.contains(&(true, b'A')));
    // Clear (0x01) was sent to both controllers.
    assert!(e1_data.iter().filter(|x| **x == (false, 0x01)).count() >= 2);
    assert!(e2_data.iter().filter(|x| **x == (false, 0x01)).count() >= 2);
}

#[cfg(not(feature = "async"))]
#[test]
fn mcp23008_init_and_pin_mapping() {
    let mut lcd = CharLcd::new_mcp23008(
        MockI2c::default(),
        DisplaySize::Lcd16x2,
        MockDelay::default(),
    );
    lcd.init().unwrap();
    lcd.set_backlight(false).unwrap();
    lcd.write_str("X").unwrap();

    let (transport, _) = lcd.destroy();
    let i2c = transport.destroy();
    assert!(
        i2c.writes
            .iter()
            .all(|(addr, _)| *addr == Mcp23008::<MockI2c>::DEFAULT_ADDRESS)
    );
    // First write must configure IODIR = 0x00.
    assert_eq!(i2c.writes[0].1, std::vec![0x00, 0x00]);
    // Second write sets GPIO idle with backlight bit (0x80).
    assert_eq!(i2c.writes[1].1, std::vec![0x09, 0x80]);

    let decoded = decode_4bit_stream(&i2c.writes[10..], 0x04, 0x02, 3);
    assert!(decoded.contains(&(false, 0x28)));
    assert!(decoded.contains(&(false, 0x01)));
    assert!(decoded.contains(&(true, b'X')));
}

#[cfg(not(feature = "async"))]
#[test]
fn aip31068_framing() {
    let mut lcd = CharLcd::new_aip31068(
        MockI2c::default(),
        DisplaySize::Lcd16x2,
        MockDelay::default(),
    );
    lcd.init().unwrap();
    lcd.write_str("Hi").unwrap();

    let (transport, _) = lcd.destroy();
    let i2c = transport.destroy();
    assert_eq!(
        i2c.writes,
        std::vec![
            (Aip31068::<MockI2c>::DEFAULT_ADDRESS, std::vec![0x00, 0x38]),
            (Aip31068::<MockI2c>::DEFAULT_ADDRESS, std::vec![0x00, 0x08]),
            (Aip31068::<MockI2c>::DEFAULT_ADDRESS, std::vec![0x00, 0x01]),
            (Aip31068::<MockI2c>::DEFAULT_ADDRESS, std::vec![0x00, 0x06]),
            (Aip31068::<MockI2c>::DEFAULT_ADDRESS, std::vec![0x00, 0x0C]),
            (Aip31068::<MockI2c>::DEFAULT_ADDRESS, std::vec![0x40, b'H']),
            (Aip31068::<MockI2c>::DEFAULT_ADDRESS, std::vec![0x40, b'i']),
        ]
    );
}

#[cfg(not(feature = "async"))]
#[test]
fn st7032i_init_and_contrast() {
    let config = St7032iConfig {
        contrast: 0x20,
        booster: true,
        follower_ratio: 4,
        bias_1_4: false,
        osc_freq: 4,
        icon: false,
    };
    let mut lcd = CharLcd::new_st7032i_with_config(
        MockI2c::default(),
        St7032i::<MockI2c>::DEFAULT_ADDRESS,
        config,
        DisplaySize::Lcd16x2,
        MockDelay::default(),
    );
    lcd.init().unwrap();
    lcd.set_contrast(0x15).unwrap();
    assert_eq!(
        lcd.set_contrast(64),
        Err(DisplayError::InvalidContrast { value: 64 })
    );

    let (transport, delay) = lcd.destroy();
    let i2c = transport.destroy();
    assert!(delay.delays_us.contains(&200_000));
    assert_eq!(
        i2c.writes,
        std::vec![
            (0x3E, std::vec![0x00, 0x38]),
            (0x3E, std::vec![0x00, 0x39]),
            (0x3E, std::vec![0x00, 0x14]),
            (0x3E, std::vec![0x00, 0x70]),
            (0x3E, std::vec![0x00, 0x56]),
            (0x3E, std::vec![0x00, 0x6C]),
            (0x3E, std::vec![0x00, 0x38]),
            (0x3E, std::vec![0x00, 0x08]),
            (0x3E, std::vec![0x00, 0x01]),
            (0x3E, std::vec![0x00, 0x06]),
            (0x3E, std::vec![0x00, 0x0C]),
            (0x3E, std::vec![0x00, 0x39]),
            (0x3E, std::vec![0x00, 0x75]),
            (0x3E, std::vec![0x00, 0x55]),
            (0x3E, std::vec![0x00, 0x38]),
        ]
    );
}

#[cfg(feature = "async")]
#[test]
fn async_adapters_smoke_test() {
    block_on(async {
        let mut pcf = CharLcd::new_pcf8574(
            MockI2c::default(),
            DisplaySize::Lcd16x2,
            MockDelay::default(),
        );
        pcf.init().await.unwrap();
        pcf.set_backlight(false).await.unwrap();
        pcf.set_cursor(1, 1).await.unwrap();
        pcf.write_str("OK").await.unwrap();

        let mut dual = CharLcd::new_pcf8574_dual(
            MockI2c::default(),
            DisplaySize::Lcd40x4,
            MockDelay::default(),
        );
        dual.init().await.unwrap();
        dual.set_cursor(0, 3).await.unwrap();
        dual.write_str("R3").await.unwrap();

        let mut mcp = CharLcd::new_mcp23008(
            MockI2c::default(),
            DisplaySize::Lcd16x2,
            MockDelay::default(),
        );
        mcp.init().await.unwrap();
        mcp.write_str("M").await.unwrap();

        let mut aip = CharLcd::new_aip31068(
            MockI2c::default(),
            DisplaySize::Lcd16x2,
            MockDelay::default(),
        );
        aip.init().await.unwrap();
        aip.write_str("A").await.unwrap();

        let mut st = CharLcd::new_st7032i(
            MockI2c::default(),
            DisplaySize::Lcd16x2,
            MockDelay::default(),
        );
        st.init().await.unwrap();
        st.set_contrast(25).await.unwrap();
        assert_eq!(
            st.set_contrast(64).await,
            Err(DisplayError::InvalidContrast { value: 64 })
        );
    });
}
