use core::marker::PhantomData;

#[cfg(not(feature = "async"))]
use embedded_hal::spi::{Error, SpiBus};
#[cfg(feature = "async")]
use embedded_hal_async::spi::{Error, SpiBus};
use smart_leds_trait::RGB8;
#[cfg(not(feature = "async"))]
use smart_leds_trait::SmartLedsWrite;
#[cfg(feature = "async")]
use smart_leds_trait::SmartLedsWriteAsync;

use crate::color::{Color, ColorOrder, color_order};
use crate::encoding::{
    BitEncoding, DEFAULT_PREAMBLE_BYTES, DEFAULT_RESET_BYTES, SPI_BYTES_PER_CHANNEL,
};
use crate::error::Ws2812Error;

/// MCU-independent WS2812 / WS2812B / SK6812 driver backed by an SPI bus MOSI
/// line.
#[derive(Debug)]
pub struct Ws2812<SPI, const BUF: usize, C = RGB8, Order = color_order::Grb>
where
    C: Color,
    Order: ColorOrder<C>,
{
    spi: SPI,
    buffer: [u8; BUF],
    encoding: BitEncoding,
    preamble_bytes: usize,
    reset_bytes: usize,
    _color: PhantomData<C>,
    _order: PhantomData<Order>,
}

impl<SPI, const BUF: usize, C, Order> Ws2812<SPI, BUF, C, Order>
where
    C: Color,
    Order: ColorOrder<C>,
{
    /// Creates a new driver using [`BitEncoding::WS2812B`],
    /// [`DEFAULT_PREAMBLE_BYTES`], and [`DEFAULT_RESET_BYTES`].
    pub const fn new(spi: SPI) -> Self {
        Self {
            spi,
            buffer: [0; BUF],
            encoding: BitEncoding::WS2812B,
            preamble_bytes: DEFAULT_PREAMBLE_BYTES,
            reset_bytes: DEFAULT_RESET_BYTES,
            _color: PhantomData,
            _order: PhantomData,
        }
    }

    /// Sets the 4-bit SPI symbol encoding.
    pub const fn with_encoding(mut self, encoding: BitEncoding) -> Self {
        self.encoding = encoding;
        self
    }

    /// Sets the number of leading `0x00` bytes sent before pixel data.
    pub const fn with_preamble_bytes(mut self, preamble_bytes: usize) -> Self {
        self.preamble_bytes = preamble_bytes;
        self
    }

    /// Sets the number of trailing `0x00` reset bytes sent after pixel data.
    pub const fn with_reset_bytes(mut self, reset_bytes: usize) -> Self {
        self.reset_bytes = reset_bytes;
        self
    }

    /// Returns the currently configured bit encoding.
    pub const fn encoding(&self) -> BitEncoding { self.encoding }

    /// Destroys the driver and returns the underlying SPI bus.
    pub fn destroy(self) -> SPI { self.spi }

    fn encode_frame<T, I>(&mut self, iterator: T) -> Result<usize, Ws2812Error>
    where
        T: IntoIterator<Item = I>,
        I: Into<C>,
    {
        let min_len = self.preamble_bytes.saturating_add(self.reset_bytes);
        if min_len > BUF {
            return Err(Ws2812Error::BufferTooSmall {
                required: min_len,
                capacity: BUF,
            });
        }

        self.buffer[..self.preamble_bytes].fill(0);
        let mut cursor = self.preamble_bytes;

        for item in iterator {
            let channels = Order::to_channels(item.into());
            let channel_bytes = channels.as_ref();
            let pixel_bytes = channel_bytes.len() * SPI_BYTES_PER_CHANNEL;
            let required = cursor
                .saturating_add(pixel_bytes)
                .saturating_add(self.reset_bytes);
            if required > BUF {
                return Err(Ws2812Error::BufferTooSmall {
                    required,
                    capacity: BUF,
                });
            }

            for &channel in channel_bytes {
                let encoded = self.encoding.encode_byte(channel);
                self.buffer[cursor..cursor + SPI_BYTES_PER_CHANNEL].copy_from_slice(&encoded);
                cursor += SPI_BYTES_PER_CHANNEL;
            }
        }

        let end = cursor + self.reset_bytes;
        self.buffer[cursor..end].fill(0);
        Ok(end)
    }
}

#[cfg(not(feature = "async"))]
impl<SPI, const BUF: usize, C, Order> SmartLedsWrite for Ws2812<SPI, BUF, C, Order>
where
    SPI: SpiBus,
    C: Color,
    Order: ColorOrder<C>,
{
    type Error = Ws2812Error;
    type Color = C;

    fn write<T, I>(&mut self, iterator: T) -> Result<(), Self::Error>
    where
        T: IntoIterator<Item = I>,
        I: Into<Self::Color>,
    {
        let len = self.encode_frame(iterator)?;
        self.spi
            .write(&self.buffer[..len])
            .map_err(|e| Ws2812Error::SpiWrite(e.kind()))?;
        self.spi
            .flush()
            .map_err(|e| Ws2812Error::SpiWrite(e.kind()))?;
        Ok(())
    }
}

#[cfg(feature = "async")]
impl<SPI, const BUF: usize, C, Order> SmartLedsWriteAsync for Ws2812<SPI, BUF, C, Order>
where
    SPI: SpiBus,
    C: Color,
    Order: ColorOrder<C>,
{
    type Error = Ws2812Error;
    type Color = C;

    async fn write<T, I>(&mut self, iterator: T) -> Result<(), Self::Error>
    where
        T: IntoIterator<Item = I>,
        I: Into<Self::Color>,
    {
        let len = self.encode_frame(iterator)?;
        self.spi
            .write(&self.buffer[..len])
            .await
            .map_err(|e| Ws2812Error::SpiWrite(e.kind()))?;
        self.spi
            .flush()
            .await
            .map_err(|e| Ws2812Error::SpiWrite(e.kind()))?;
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    extern crate std;

    use std::vec;
    use std::vec::Vec;

    use embedded_hal::spi::{Error, ErrorKind, ErrorType};
    use smart_leds_trait::RGBW;
    #[cfg(not(feature = "async"))]
    use smart_leds_trait::White;

    use super::*;
    use crate::encoding::buffer_size;

    #[derive(Debug, Clone, Copy, Eq, PartialEq)]
    struct MockSpiError(ErrorKind);

    impl Error for MockSpiError {
        fn kind(&self) -> ErrorKind { self.0 }
    }

    #[derive(Debug, Default, Eq, PartialEq)]
    struct MockSpiBus {
        writes: Vec<Vec<u8>>,
        flushes: usize,
        fail_write: Option<ErrorKind>,
        fail_flush: Option<ErrorKind>,
    }

    impl ErrorType for MockSpiBus {
        type Error = MockSpiError;
    }

    #[cfg(not(feature = "async"))]
    impl embedded_hal::spi::SpiBus for MockSpiBus {
        fn read(&mut self, _words: &mut [u8]) -> Result<(), Self::Error> { Ok(()) }

        fn write(&mut self, words: &[u8]) -> Result<(), Self::Error> {
            if let Some(kind) = self.fail_write {
                return Err(MockSpiError(kind));
            }
            self.writes.push(words.to_vec());
            Ok(())
        }

        fn transfer(&mut self, _read: &mut [u8], write: &[u8]) -> Result<(), Self::Error> {
            self.write(write)
        }

        fn transfer_in_place(&mut self, _words: &mut [u8]) -> Result<(), Self::Error> { Ok(()) }

        fn flush(&mut self) -> Result<(), Self::Error> {
            if let Some(kind) = self.fail_flush {
                return Err(MockSpiError(kind));
            }
            self.flushes += 1;
            Ok(())
        }
    }

    #[cfg(feature = "async")]
    impl embedded_hal_async::spi::SpiBus for MockSpiBus {
        async fn read(&mut self, _words: &mut [u8]) -> Result<(), Self::Error> { Ok(()) }

        async fn write(&mut self, words: &[u8]) -> Result<(), Self::Error> {
            if let Some(kind) = self.fail_write {
                return Err(MockSpiError(kind));
            }
            self.writes.push(words.to_vec());
            Ok(())
        }

        async fn transfer(&mut self, _read: &mut [u8], write: &[u8]) -> Result<(), Self::Error> {
            self.write(write).await
        }

        async fn transfer_in_place(&mut self, _words: &mut [u8]) -> Result<(), Self::Error> {
            Ok(())
        }

        async fn flush(&mut self) -> Result<(), Self::Error> {
            if let Some(kind) = self.fail_flush {
                return Err(MockSpiError(kind));
            }
            self.flushes += 1;
            Ok(())
        }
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
            if let Poll::Ready(out) = fut.as_mut().poll(&mut cx) {
                return out;
            }
        }
    }

    #[test]
    fn bit_encoding_ws2812b_and_sk6812() {
        assert_eq!(BitEncoding::default(), BitEncoding::WS2812B);
        assert_eq!(BitEncoding::WS2812B.encode_byte(0x00), [0x88; 4]);
        assert_eq!(BitEncoding::WS2812B.encode_byte(0xFF), [0xEE; 4]);
        assert_eq!(BitEncoding::WS2812B.encode_byte(0xAA), [0xE8; 4]);
        assert_eq!(BitEncoding::WS2812B.encode_byte(0x55), [0x8E; 4]);
        assert_eq!(
            BitEncoding::WS2812B.encode_byte(0x81),
            [0xE8, 0x88, 0x88, 0x8E]
        );

        assert_eq!(BitEncoding::SK6812.encode_byte(0x00), [0x88; 4]);
        assert_eq!(BitEncoding::SK6812.encode_byte(0xFF), [0xCC; 4]);
        assert_eq!(
            BitEncoding::SK6812.encode_byte(0x81),
            [0xC8, 0x88, 0x88, 0x8C]
        );
    }

    #[test]
    fn buffer_size_calculations() {
        assert_eq!(buffer_size::<RGB8>(1), 4 + 12 + 120);
        assert_eq!(buffer_size::<RGBW<u8>>(1), 4 + 16 + 120);
    }

    #[cfg(not(feature = "async"))]
    #[test]
    fn sync_color_orders_and_frame_layout() {
        let pixel = RGB8::new(0xFF, 0x00, 0xAA);

        let mut grb = Ws2812::<_, { buffer_size::<RGB8>(1) }>::new(MockSpiBus::default());
        grb.write([pixel]).unwrap();
        let grb_spi = grb.destroy();
        assert_eq!(grb_spi.flushes, 1);
        let mut expected_grb = vec![0; DEFAULT_PREAMBLE_BYTES];
        expected_grb.extend_from_slice(&[0x88; 4]); // G
        expected_grb.extend_from_slice(&[0xEE; 4]); // R
        expected_grb.extend_from_slice(&[0xE8; 4]); // B
        expected_grb.extend(core::iter::repeat_n(0, DEFAULT_RESET_BYTES));
        assert_eq!(grb_spi.writes, vec![expected_grb]);

        let mut rgb = Ws2812::<_, { buffer_size::<RGB8>(1) }, RGB8, color_order::Rgb>::new(
            MockSpiBus::default(),
        );
        rgb.write([pixel]).unwrap();
        let rgb_spi = rgb.destroy();
        let mut expected_rgb = vec![0; DEFAULT_PREAMBLE_BYTES];
        expected_rgb.extend_from_slice(&[0xEE; 4]); // R
        expected_rgb.extend_from_slice(&[0x88; 4]); // G
        expected_rgb.extend_from_slice(&[0xE8; 4]); // B
        expected_rgb.extend(core::iter::repeat_n(0, DEFAULT_RESET_BYTES));
        assert_eq!(rgb_spi.writes, vec![expected_rgb]);

        let rgbw_pixel = RGBW {
            r: 0xFF,
            g: 0x00,
            b: 0xAA,
            a: White(0x55),
        };
        let mut grbw =
            Ws2812::<_, { buffer_size::<RGBW<u8>>(1) }, RGBW<u8>, color_order::Grbw>::new(
                MockSpiBus::default(),
            );
        grbw.write([rgbw_pixel]).unwrap();
        let grbw_spi = grbw.destroy();
        let mut expected_grbw = vec![0; DEFAULT_PREAMBLE_BYTES];
        expected_grbw.extend_from_slice(&[0x88; 4]); // G
        expected_grbw.extend_from_slice(&[0xEE; 4]); // R
        expected_grbw.extend_from_slice(&[0xE8; 4]); // B
        expected_grbw.extend_from_slice(&[0x8E; 4]); // W
        expected_grbw.extend(core::iter::repeat_n(0, DEFAULT_RESET_BYTES));
        assert_eq!(grbw_spi.writes, vec![expected_grbw]);

        let mut rgbw =
            Ws2812::<_, { buffer_size::<RGBW<u8>>(1) }, RGBW<u8>, color_order::Rgbw>::new(
                MockSpiBus::default(),
            );
        rgbw.write([rgbw_pixel]).unwrap();
        let rgbw_spi = rgbw.destroy();
        let mut expected_rgbw = vec![0; DEFAULT_PREAMBLE_BYTES];
        expected_rgbw.extend_from_slice(&[0xEE; 4]); // R
        expected_rgbw.extend_from_slice(&[0x88; 4]); // G
        expected_rgbw.extend_from_slice(&[0xE8; 4]); // B
        expected_rgbw.extend_from_slice(&[0x8E; 4]); // W
        expected_rgbw.extend(core::iter::repeat_n(0, DEFAULT_RESET_BYTES));
        assert_eq!(rgbw_spi.writes, vec![expected_rgbw]);
    }

    #[cfg(not(feature = "async"))]
    #[test]
    fn sync_partial_write_and_errors() {
        let mut partial = Ws2812::<_, { buffer_size::<RGB8>(3) }>::new(MockSpiBus::default())
            .with_preamble_bytes(2)
            .with_reset_bytes(4);
        partial.write([RGB8::new(0, 0, 0)]).unwrap();
        let spi = partial.destroy();
        assert_eq!(spi.writes[0].len(), 2 + 12 + 4);

        let mut too_many = Ws2812::<_, { buffer_size::<RGB8>(1) }>::new(MockSpiBus::default());
        assert_eq!(
            too_many.write([RGB8::new(0, 0, 0), RGB8::new(1, 1, 1)]),
            Err(Ws2812Error::BufferTooSmall {
                required: 4 + 24 + 120,
                capacity: buffer_size::<RGB8>(1),
            })
        );
        assert!(too_many.destroy().writes.is_empty());

        let mut tiny = Ws2812::<_, 8>::new(MockSpiBus::default());
        assert_eq!(
            tiny.write(core::iter::empty::<RGB8>()),
            Err(Ws2812Error::BufferTooSmall {
                required: DEFAULT_PREAMBLE_BYTES + DEFAULT_RESET_BYTES,
                capacity: 8,
            })
        );
        assert!(tiny.destroy().writes.is_empty());

        let mut fail_write = Ws2812::<_, { buffer_size::<RGB8>(1) }>::new(MockSpiBus {
            fail_write: Some(ErrorKind::Overrun),
            ..MockSpiBus::default()
        });
        assert_eq!(
            fail_write.write([RGB8::new(0, 0, 0)]),
            Err(Ws2812Error::SpiWrite(ErrorKind::Overrun))
        );

        let mut fail_flush = Ws2812::<_, { buffer_size::<RGB8>(1) }>::new(MockSpiBus {
            fail_flush: Some(ErrorKind::Other),
            ..MockSpiBus::default()
        });
        assert_eq!(
            fail_flush.write([RGB8::new(0, 0, 0)]),
            Err(Ws2812Error::SpiWrite(ErrorKind::Other))
        );
    }

    #[cfg(feature = "async")]
    #[test]
    fn async_write_and_error_propagation() {
        block_on(async {
            let mut led = Ws2812::<_, { buffer_size::<RGB8>(1) }, RGB8, color_order::Rgb>::new(
                MockSpiBus::default(),
            );
            led.write([RGB8::new(0xFF, 0x00, 0xAA)]).await.unwrap();
            let spi = led.destroy();
            assert_eq!(spi.flushes, 1);
            let mut expected = vec![0; DEFAULT_PREAMBLE_BYTES];
            expected.extend_from_slice(&[0xEE; 4]); // R
            expected.extend_from_slice(&[0x88; 4]); // G
            expected.extend_from_slice(&[0xE8; 4]); // B
            expected.extend(core::iter::repeat_n(0, DEFAULT_RESET_BYTES));
            assert_eq!(spi.writes, vec![expected]);

            let mut fail_write = Ws2812::<_, { buffer_size::<RGB8>(1) }>::new(MockSpiBus {
                fail_write: Some(ErrorKind::ModeFault),
                ..MockSpiBus::default()
            });
            assert_eq!(
                fail_write.write([RGB8::new(0, 0, 0)]).await,
                Err(Ws2812Error::SpiWrite(ErrorKind::ModeFault))
            );
        });
    }
}
